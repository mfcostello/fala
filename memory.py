"""SQLite mistake log + SM-2 review schedule (the algorithm Anki is based on).

Playbook rules: M-01, M-02, L-01, L-05, T-02, T-03, T-06, UI-08

Also stores: the learner's level (L-01), sessions (for the end-of-session summary, T-03),
tutor replies rejected by the checkers (T-02), and listening-scene scores (T-06, G-2).
"""

import json
import os
import sqlite3
import time
from pathlib import Path

DAY = 86400
DEFAULT_DB = Path(os.environ.get("PT_TUTOR_DB", Path(__file__).with_name("mistakes.db")))

SCHEMA = """
CREATE TABLE IF NOT EXISTS mistakes (
    id             INTEGER PRIMARY KEY,
    you_said       TEXT NOT NULL,
    correct        TEXT NOT NULL,
    type           TEXT NOT NULL,   -- verb_conjugation, gender, prepositions, brazilianism, ...
    explanation    TEXT NOT NULL,   -- simple pt-PT
    explanation_es TEXT NOT NULL,   -- Spanish line
    context        TEXT,            -- the full sentence the learner said
    times_made     INTEGER NOT NULL DEFAULT 1,
    created_at     REAL NOT NULL,
    last_session   INTEGER,
    reps           INTEGER NOT NULL DEFAULT 0,      -- SM-2 state
    interval_d     INTEGER NOT NULL DEFAULT 0,
    ef             REAL NOT NULL DEFAULT 2.5,
    due_at         REAL NOT NULL,
    UNIQUE (you_said, correct)
);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY, started_at REAL NOT NULL, level TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS session_mistakes (   -- every correction made in a session, even repeats
    session_id INTEGER NOT NULL, mistake_id INTEGER NOT NULL, at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY, session_id INTEGER, at REAL NOT NULL, regenerations INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS tutor_slips (       -- tutor drafts rejected by the checkers (T-02)
    id INTEGER PRIMARY KEY, at REAL NOT NULL, reply TEXT NOT NULL, findings TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scene_runs (
    id INTEGER PRIMARY KEY, scene TEXT NOT NULL, kind TEXT NOT NULL, at REAL NOT NULL,
    score REAL                                -- listening: share of questions answered right
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

LEVELS = ("A0", "A1", "A2", "B1", "B2", "C1")

# Anki-style buttons -> SM-2 quality (0-5)
GRADES = {1: ("De novo / Otra vez", 1), 2: ("Difícil", 3), 3: ("Bem / Bien", 4), 4: ("Fácil", 5)}


def sm2(quality: int, reps: int, interval: int, ef: float) -> tuple[int, int, float]:
    """One SM-2 step (Wozniak, 1987). Returns (reps, interval_days, ef)."""
    if quality < 3:
        reps, interval = 0, 1
    else:
        reps += 1
        interval = 1 if reps == 1 else 6 if reps == 2 else round(interval * ef)
    ef = max(1.3, ef + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    return reps, interval, ef


class Memory:
    def __init__(self, path: Path | str = DEFAULT_DB):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(sessions)")}
        if "ended_at" not in cols:  # added for minutes practised (UI-08)
            self.conn.execute("ALTER TABLE sessions ADD COLUMN ended_at REAL")
            self.conn.commit()

    # level (L-01) ---------------------------------------------------------
    def level(self) -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key = 'level'").fetchone()
        return row["value"] if row else "A0"

    def set_level(self, level: str) -> None:
        if level not in LEVELS:
            raise ValueError(f"Level must be one of {LEVELS}")
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('level', ?)", (level,))
        self.conn.commit()

    # sessions -------------------------------------------------------------
    def start_session(self) -> int:
        cur = self.conn.execute("INSERT INTO sessions (started_at, level) VALUES (?, ?)",
                                (time.time(), self.level()))
        self.conn.commit()
        return cur.lastrowid

    def touch_session(self, session_id: int | None) -> None:
        """Marks the session as still going (or ended) now: minutes count even if the page is closed."""
        if session_id:
            self.conn.execute("UPDATE sessions SET ended_at = ? WHERE id = ?", (time.time(), session_id))
            self.conn.commit()

    # practice time and streak (UI-08) ------------------------------------
    def minutes_by_day(self, days: int = 7) -> list[tuple[str, float]]:
        """[(YYYY-MM-DD, minutes)] for the last `days` days, oldest first, today last."""
        import datetime as dt

        today = dt.date.today()
        out = {(today - dt.timedelta(d)).isoformat(): 0.0 for d in range(days - 1, -1, -1)}
        rows = self.conn.execute("SELECT started_at, ended_at FROM sessions WHERE ended_at IS NOT NULL "
                                 "AND started_at >= ?", (time.time() - (days + 1) * DAY,)).fetchall()
        for r in rows:
            day = dt.date.fromtimestamp(r["started_at"]).isoformat()
            if day in out:  # a session left open for hours counts as at most an hour
                out[day] += min(r["ended_at"] - r["started_at"], 3600) / 60
        return list(out.items())

    def streak(self) -> int:
        """Days in a row with practice, ending today (or yesterday, if today isn't done yet)."""
        import datetime as dt

        days = {dt.date.fromtimestamp(r[0]) for r in self.conn.execute(
            "SELECT started_at FROM sessions WHERE ended_at IS NOT NULL AND ended_at - started_at >= 60")}
        day = dt.date.today()
        if day not in days:
            day -= dt.timedelta(1)
        n = 0
        while day in days:
            n, day = n + 1, day - dt.timedelta(1)
        return n

    def mistakes_by_type(self) -> list[dict]:
        """Per type: how many mistakes, and how many are mastered (reviewed well twice: 6+ day interval)."""
        rows = self.conn.execute(
            "SELECT type, COUNT(*) AS n, SUM(interval_d >= 6) AS mastered, SUM(times_made) AS made "
            "FROM mistakes GROUP BY type ORDER BY n DESC").fetchall()
        return [dict(r) for r in rows]

    def accent_mistakes_by_week(self) -> tuple[int, int]:
        """(this week, last week): Brazilian forms, Spanish interference and clitic slips you made (G-4)."""
        now = time.time()
        q = ("SELECT COUNT(*) FROM session_mistakes s JOIN mistakes m ON m.id = s.mistake_id "
             "WHERE m.type IN ('brazilianism', 'spanish_interference', 'clitics') AND s.at >= ? AND s.at < ?")
        return (self.conn.execute(q, (now - 7 * DAY, now)).fetchone()[0],
                self.conn.execute(q, (now - 14 * DAY, now - 7 * DAY)).fetchone()[0])

    def scenes_today(self) -> int:
        """Scenes (role-play or listening) finished today: the home page ticks the scene step (UI-02)."""
        import datetime as dt

        midnight = dt.datetime.combine(dt.date.today(), dt.time()).timestamp()
        return self.conn.execute("SELECT COUNT(*) FROM scene_runs WHERE at >= ?", (midnight,)).fetchone()[0]

    def scene_counts(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT scene, kind, COUNT(*) AS n, AVG(score) AS avg_score "
                                 "FROM scene_runs GROUP BY scene, kind").fetchall()

    # mistakes (M-01) ------------------------------------------------------
    def log_mistake(self, c, context: str, session_id: int | None = None) -> int:
        """`c` has you_said, correct, type, explanation, explanation_es.
        A new mistake is due now; a repeated one is counted and sent back to the start."""
        now = time.time()
        key = (c.you_said.strip().lower(), c.correct.strip())
        self.conn.execute(
            """INSERT INTO mistakes (you_said, correct, type, explanation, explanation_es, context,
                                     created_at, last_session, due_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (you_said, correct) DO UPDATE SET
                   times_made = times_made + 1, context = excluded.context,
                   last_session = excluded.last_session,
                   reps = 0, interval_d = 0, due_at = excluded.due_at""",
            (*key, c.type, c.explanation, c.explanation_es, context, now, session_id, now),
        )
        mid = self.conn.execute("SELECT id FROM mistakes WHERE you_said = ? AND correct = ?", key).fetchone()[0]
        if session_id is not None:
            self.conn.execute("INSERT INTO session_mistakes VALUES (?, ?, ?)", (session_id, mid, now))
        self.conn.commit()
        return mid

    def session_mistakes(self, session_id: int) -> list[sqlite3.Row]:
        return self.conn.execute(
            """SELECT m.*, COUNT(*) AS n_session FROM session_mistakes s JOIN mistakes m ON m.id = s.mistake_id
               WHERE s.session_id = ? GROUP BY m.id ORDER BY m.type, n_session DESC""", (session_id,)
        ).fetchall()

    def corrections_in(self, context: str) -> list[tuple[str, str]]:
        """All logged (you_said, correct) pairs for one sentence, to fix the whole sentence in a drill."""
        rows = self.conn.execute("SELECT you_said, correct FROM mistakes WHERE context = ?", (context,)).fetchall()
        return [(r["you_said"], r["correct"]) for r in rows]

    # review (M-02) --------------------------------------------------------
    def due(self, limit: int = 20) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM mistakes WHERE due_at <= ? ORDER BY due_at LIMIT ?", (time.time(), limit)
        ).fetchall()

    def review(self, mistake_id: int, quality: int) -> int:
        row = self.conn.execute("SELECT * FROM mistakes WHERE id = ?", (mistake_id,)).fetchone()
        reps, interval, ef = sm2(quality, row["reps"], row["interval_d"], row["ef"])
        self.conn.execute("UPDATE mistakes SET reps = ?, interval_d = ?, ef = ?, due_at = ? WHERE id = ?",
                          (reps, interval, ef, time.time() + interval * DAY, mistake_id))
        self.conn.commit()
        return interval

    # tutor quality (T-02) -------------------------------------------------
    def log_turn(self, session_id: int | None, regenerations: int, rejected: list) -> None:
        now = time.time()
        self.conn.execute("INSERT INTO turns (session_id, at, regenerations) VALUES (?, ?, ?)",
                          (session_id, now, regenerations))
        for reply, findings in rejected:
            self.conn.execute(
                "INSERT INTO tutor_slips (at, reply, findings) VALUES (?, ?, ?)",
                (now, reply, json.dumps([f.__dict__ for f in findings], ensure_ascii=False)))
        self.conn.commit()

    # scenes (T-04, T-06) --------------------------------------------------
    def log_scene(self, scene: str, kind: str, score: float | None = None) -> None:
        self.conn.execute("INSERT INTO scene_runs (scene, kind, at, score) VALUES (?, ?, ?, ?)",
                          (scene, kind, time.time(), score))
        self.conn.commit()

    def last_scene_runs(self) -> dict[str, float]:
        rows = self.conn.execute("SELECT scene, MAX(at) AS last FROM scene_runs GROUP BY scene").fetchall()
        return {r["scene"]: r["last"] for r in rows}

    def last_kind(self) -> str | None:
        row = self.conn.execute("SELECT kind FROM scene_runs ORDER BY at DESC LIMIT 1").fetchone()
        return row["kind"] if row else None

    # stats ----------------------------------------------------------------
    def stats(self) -> dict:
        q = lambda sql, *a: self.conn.execute(sql, a).fetchone()[0]  # noqa: E731
        return {
            "level": self.level(),
            "sessions": q("SELECT COUNT(*) FROM sessions"),
            "mistakes": q("SELECT COUNT(*) FROM mistakes"),
            "due": q("SELECT COUNT(*) FROM mistakes WHERE due_at <= ?", time.time()),
            "by_type": self.conn.execute(
                "SELECT type, COUNT(*) AS n, SUM(times_made) AS made FROM mistakes "
                "GROUP BY type ORDER BY made DESC").fetchall(),
            "top": self.conn.execute(
                "SELECT you_said, correct, times_made FROM mistakes ORDER BY times_made DESC LIMIT 5").fetchall(),
            "turns": q("SELECT COUNT(*) FROM turns"),
            "turns_regenerated": q("SELECT COUNT(*) FROM turns WHERE regenerations > 0"),
            "listening_avg": q("SELECT AVG(score) FROM scene_runs WHERE kind = 'listening'"),
        }
