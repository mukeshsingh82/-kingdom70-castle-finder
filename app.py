import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
from pathlib import Path

st.set_page_config(
    page_title="Kingdom 70 Castle Finder",
    page_icon="🏰",
    layout="wide"
)

# DATABASE
conn = sqlite3.connect("kingdom70.db", check_same_thread=False)

conn.execute("""
CREATE TABLE IF NOT EXISTS castles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player TEXT,
    guild TEXT,
    status TEXT,
    level INTEGER,
    x INTEGER,
    y INTEGER,
    shield TEXT,
    food REAL,
    wood REAL,
    stone REAL,
    ore REAL
)
""")
conn.commit()

st.markdown("""
<style>
.stApp {
    background: #0b1220;
    color: white;
}
h1, h2, h3, p, label {
    color: white !important;
}
[data-testid="stMetric"] {
    background: #17243a;
    padding: 15px;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)

st.title("🏰 Kingdom 70 Castle Finder")
st.caption("Top Lords | Kingdom 70")

st.warning(
    "This application uses imported or manually entered data. "
    "It does not scan live game servers."
)

# NAVIGATION
page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Player Finder",
        "Unallied Castles",
        "Kingdom Map",
        "Resource Tracker",
        "Add Castle",
        "Import CSV"
    ]
)

def get_data():
    return pd.read_sql_query(
        "SELECT * FROM castles", conn
    )

df = get_data()

# DASHBOARD
if page == "Dashboard":

    st.header("Kingdom Overview")

    a, b, c, d = st.columns(4)

    a.metric("Total Castles", len(df))
    b.metric(
        "Unallied",
        len(df[df.status == "Confirmed Unallied"])
    )
    c.metric("Allied", len(df[df.status == "Allied"]))
    d.metric("Unknown", len(df[df.status == "Unknown"]))

    st.subheader("Recent Castle Records")
    st.dataframe(df, use_container_width=True)

# PLAYER FINDER
elif page == "Player Finder":

    st.header("🔎 Player Finder")

    search = st.text_input("Enter Player Name")

    if search:
        result = df[
            df.player.str.contains(
                search, case=False, na=False
            )
        ]
        st.dataframe(result, use_container_width=True)

# UNALLIED CASTLES
elif page == "Unallied Castles":

    st.header("🎯 Unallied Castle Finder")

    level = st.slider("Minimum Castle Level", 1, 35, 1)

    result = df[
        (df.status == "Confirmed Unallied") &
        (df.level >= level)
    ]

    st.metric("Confirmed Unallied Castles", len(result))
    st.dataframe(result, use_container_width=True)

    st.download_button(
        "Download Results",
        result.to_csv(index=False),
        "unallied_castles.csv"
    )

# KINGDOM MAP
elif page == "Kingdom Map":

    st.header("🗺 Kingdom Map")

    map_data = df.dropna(subset=["x", "y"])

    if not map_data.empty:
        fig = px.scatter(
            map_data,
            x="x",
            y="y",
            color="status",
            hover_name="player",
            hover_data=["level", "guild"],
            title="Kingdom 70 Castle Coordinates"
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Import castle coordinates to display the map.")

# RESOURCE TRACKER
elif page == "Resource Tracker":

    st.header("📦 Resource Tracker")

    if not df.empty:
        resources = df.copy()

        cols = ["food", "wood", "stone", "ore"]

        resources["total"] = resources[cols].fillna(0).sum(axis=1)

        resources = resources.sort_values(
            "total", ascending=False
        )

        st.dataframe(
            resources[
                ["player", "food", "wood", "stone", "ore", "total"]
            ],
            use_container_width=True
        )
    else:
        st.info("No resource reports available.")

# ADD CASTLE
elif page == "Add Castle":

    st.header("➕ Add Castle")

    with st.form("castle_form"):

        player = st.text_input("Player Name")
        guild = st.text_input("Alliance / Guild")

        status = st.selectbox(
            "Alliance Status",
            ["Unknown", "Allied", "Confirmed Unallied"]
        )

        level = st.number_input("Castle Level", 1, 35, 1)

        x = st.number_input("X Coordinate", 0, 10000, 0)
        y = st.number_input("Y Coordinate", 0, 10000, 0)

        shield = st.selectbox(
            "Shield Status",
            ["Unknown", "Shielded", "Unshielded"]
        )

        food = st.number_input("Food", min_value=0)
        wood = st.number_input("Wood", min_value=0)
        stone = st.number_input("Stone", min_value=0)
        ore = st.number_input("Ore", min_value=0)

        submit = st.form_submit_button("Save Castle")

        if submit:

            if not player.strip():
                st.error("Player name is required.")

            else:
                conn.execute("""
                    INSERT INTO castles
                    (player, guild, status, level, x, y,
                     shield, food, wood, stone, ore)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    player, guild, status, level, x, y,
                    shield, food, wood, stone, ore
                ))

                conn.commit()
                st.success("Castle saved successfully!")
                st.rerun()

# CSV IMPORT
elif page == "Import CSV":

    st.header("📁 Import Kingdom Data")

    uploaded = st.file_uploader(
        "Upload CSV File",
        type=["csv"]
    )

    if uploaded:

        imported = pd.read_csv(uploaded)

        st.dataframe(imported.head())

        if st.button("Import Records"):

            required = [
                "player", "guild", "status",
                "level", "x", "y"
            ]

            if not all(c in imported.columns for c in required):
                st.error("CSV is missing required columns.")

            else:
                for _, row in imported.iterrows():

                    conn.execute("""
                        INSERT INTO castles
                        (player, guild, status, level, x, y,
                         shield, food, wood, stone, ore)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        row["player"],
                        row["guild"],
                        row["status"],
                        row["level"],
                        row["x"],
                        row["y"],
                        row.get("shield", "Unknown"),
                        row.get("food", None),
                        row.get("wood", None),
                        row.get("stone", None),
                        row.get("ore", None)
                    ))

                conn.commit()
                st.success("CSV imported successfully!")
                st.rerun()

st.sidebar.divider()
st.sidebar.caption("KINGDOM 70 | CASTLE FINDER")
st.sidebar.caption("Local database • No live game connection")