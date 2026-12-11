
"""SQLite persistence for Kingdom 70 Castle Finder."""
from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd

DB_PATH = Path(__file__).with_name("kingdom70.sqlite3")
ALLIANCE_STATUSES = ("Allied", "Confirmed Unallied", "Unknown")

def now_utc():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

@contextmanager
def connect(path=DB_PATH):
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db(path=DB_PATH):
    with connect(path) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS castles (
          id INTEGER PRIMARY KEY,
          kingdom TEXT NOT NULL DEFAULT '70',
          player_name TEXT NOT NULL,
          castle_level INTEGER,
          alliance TEXT,
          alliance_status TEXT NOT NULL DEFAULT 'Unknown',
          x INTEGER NOT NULL,
          y INTEGER NOT NULL,
          shield_status TEXT,
          profile_url TEXT,
          last_updated TEXT NOT NULL,
          data_source TEXT NOT NULL DEFAULT 'manual',
          demo INTEGER NOT NULL DEFAULT 0,
          UNIQUE(kingdom,x,y)
        );
        CREATE TABLE IF NOT EXISTS resource_reports (
          id INTEGER PRIMARY KEY,
          castle_id INTEGER NOT NULL REFERENCES castles(id) ON DELETE CASCADE,
          food REAL, wood REAL, stone REAL, ore REAL,
          reported_at TEXT NOT NULL,
          source TEXT NOT NULL DEFAULT 'manual',
          notes TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_castles_player
        ON castles(player_name COLLATE NOCASE);
        CREATE INDEX IF NOT EXISTS idx_reports_castle_date
        ON resource_reports(castle_id,reported_at DESC);
        """)

def upsert_castle(row, path=DB_PATH):
    player = str(row.get("player_name","")).strip()
    if not player:
        raise ValueError("Player name required")

    alliance = str(row.get("alliance") or "").strip() or None
    status = row.get("alliance_status") or (
        "Allied" if alliance else "Unknown"
    )

    if status not in ALLIANCE_STATUSES:
        raise ValueError("Invalid alliance status")
    if status == "Allied" and not alliance:
        raise ValueError("Alliance name required")
    if status == "Confirmed Unallied" and alliance:
        raise ValueError("Unallied castle cannot have a guild")

    kingdom = str(row.get("kingdom") or "70").replace("KINGDOM ","")
    x, y = int(row["x"]), int(row["y"])

    if x < 0 or y < 0:
        raise ValueError("Invalid coordinates")

    with connect(path) as c:
        c.execute("""
        INSERT INTO castles
        (kingdom,player_name,castle_level,alliance,alliance_status,
         x,y,shield_status,last_updated,data_source,demo)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(kingdom,x,y) DO UPDATE SET
        player_name=excluded.player_name,
        castle_level=excluded.castle_level,
        alliance=excluded.alliance,
        alliance_status=excluded.alliance_status,
        shield_status=excluded.shield_status,
        last_updated=excluded.last_updated
        """, (
            kingdom,player,row.get("castle_level"),alliance,status,
            x,y,row.get("shield_status"),now_utc(),
            row.get("data_source","manual"),int(bool(row.get("demo",False)))
        ))
        result=c.execute(
            "SELECT id FROM castles WHERE kingdom=? AND x=? AND y=?",
            (kingdom,x,y)
        ).fetchone()
        return result["id"]

def add_resource_report(castle_id, values, path=DB_PATH):
    fields=[
        None if values.get(k) in (None,"") else float(values[k])
        for k in ("food","wood","stone","ore")
    ]
    if all(v is None for v in fields):
        raise ValueError("At least one resource quantity required")
    if any(v is not None and v < 0 for v in fields):
        raise ValueError("Negative resources not allowed")

    with connect(path) as c:
        c.execute("""
        INSERT INTO resource_reports
        (castle_id,food,wood,stone,ore,reported_at)
        VALUES (?,?,?,?,?,?)
        """,(castle_id,*fields,now_utc()))

def castles_df(path=DB_PATH):
    with connect(path) as c:
        return pd.read_sql_query(
            "SELECT * FROM castles ORDER BY castle_level DESC",c
        )

def latest_resources_df(path=DB_PATH):
    query="""
    SELECT c.*,r.food,r.wood,r.stone,r.ore,
    r.reported_at AS resource_updated
    FROM castles c
    LEFT JOIN resource_reports r
    ON r.id=(
      SELECT id FROM resource_reports rr
      WHERE rr.castle_id=c.id
      ORDER BY rr.reported_at DESC,rr.id DESC LIMIT 1
    )
    """
    with connect(path) as c:
        return pd.read_sql_query(query,c)
