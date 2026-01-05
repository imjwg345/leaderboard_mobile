# leaderboard_mobile.py
# 모바일/태블릿 전용 랭킹 대시보드 (Firestore 읽기)
# - TOP 랭킹(전체)
# - 최근 기록(10)
# - 전체 통계(총플레이/총승리/평균 시도)

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st
import firebase_admin
from firebase_admin import credentials, firestore

COL_PLAYERS = "updown_players"
COL_LOGS = "updown_game_logs"
KST = ZoneInfo("Asia/Seoul")


@st.cache_resource
def get_db():
    if not firebase_admin._apps:
        if "FIREBASE_SERVICE_ACCOUNT" in st.secrets:
            cred = credentials.Certificate(dict(st.secrets["FIREBASE_SERVICE_ACCOUNT"]))
            firebase_admin.initialize_app(cred)
        elif "FIREBASE_CRED_PATH" in st.secrets:
            cred = credentials.Certificate(st.secrets["FIREBASE_CRED_PATH"])
            firebase_admin.initialize_app(cred)
        else:
            raise RuntimeError("st.secrets에 FIREBASE_SERVICE_ACCOUNT 또는 FIREBASE_CRED_PATH가 필요합니다.")
    return firestore.client()


def fetch_players(db, limit=10):
    rows = []
    for doc in db.collection(COL_PLAYERS).stream():
        d = doc.to_dict() or {}
        a = d.get("best_attempts")
        if a is None:
            continue
        t = d.get("best_time_sec", 10**9)
        rows.append(
            {
                "nickname": doc.id,
                "best_attempts": int(a),
                "best_time_sec": float(t) if t is not None else 10**9,
                "wins": int(d.get("wins", 0)),
                "plays": int(d.get("plays", 0)),
            }
        )
    rows.sort(key=lambda x: (x["best_attempts"], x["best_time_sec"]))
    return rows[:limit]


def fetch_recent(db, limit=10):
    q = db.collection(COL_LOGS).order_by("ts", direction=firestore.Query.DESCENDING).limit(limit)
    rows = []
    for doc in q.stream():
        d = doc.to_dict() or {}
        ts = d.get("ts")
        ts_str = ""
        if ts is not None:
            try:
                ts_str = ts.to_datetime().astimezone(KST).strftime("%m/%d %H:%M")
            except Exception:
                ts_str = str(ts)
        rows.append(
            {
                "time": ts_str,
                "nick": d.get("name", ""),
                "result": d.get("result", ""),
                "attempts": d.get("attempts", ""),
                "sec": d.get("time_sec", ""),
            }
        )
    return rows


def fetch_stats(db, recent):
    total_plays = 0
    total_wins = 0
    for doc in db.collection(COL_PLAYERS).stream():
        d = doc.to_dict() or {}
        total_plays += int(d.get("plays", 0))
        total_wins += int(d.get("wins", 0))

    win_attempts = []
    for r in recent:
        if str(r.get("result", "")).lower() == "win":
            try:
                win_attempts.append(int(r.get("attempts")))
            except Exception:
                pass
    avg = (sum(win_attempts) / len(win_attempts)) if win_attempts else None
    return total_plays, total_wins, avg


st.set_page_config(page_title="The Random — Ranking", page_icon="🏆", layout="centered")
st.title("🏆 랭킹")

db = get_db()

top = fetch_players(db, limit=10)
recent = fetch_recent(db, limit=10)
total_plays, total_wins, avg_win_attempts = fetch_stats(db, recent)

c1, c2, c3 = st.columns(3)
with c1:
    st.metric("총 플레이", total_plays)
with c2:
    st.metric("총 승리", total_wins)
with c3:
    st.metric("평균 시도(승)", "-" if avg_win_attempts is None else f"{avg_win_attempts:.2f}")

st.divider()

st.subheader("TOP 10")
if not top:
    st.info("랭킹 데이터가 없습니다.")
else:
    # 모바일은 표가 길면 불편해서 핵심만
    compact = [{"#": i+1, "nick": r["nickname"], "best": r["best_attempts"], "sec": "-" if r["best_time_sec"] >= 10**9 else f"{r['best_time_sec']:.2f}"} for i, r in enumerate(top)]
    st.dataframe(compact, use_container_width=True, hide_index=True)

st.divider()

st.subheader("최근 기록(10)")
if not recent:
    st.info("최근 기록이 없습니다.")
else:
    st.dataframe(recent, use_container_width=True, hide_index=True)

st.caption("※ Firestore 읽기 전용 화면")
