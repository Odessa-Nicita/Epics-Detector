# import streamlit as st
# import pandas as pd
# import requests
# from requests.auth import HTTPBasicAuth
# import os
# import io
# from dotenv import load_dotenv
# from sentence_transformers import SentenceTransformer, util
# from openpyxl import load_workbook
# from openpyxl.styles import PatternFill
# import re
# import time
# from requests.adapters import HTTPAdapter, Retry

# # ---------------------------
# # Load environment variables
# # ---------------------------
# load_dotenv()
# EMAIL = os.getenv("JIRA_EMAIL")
# API_TOKEN = os.getenv("JIRA_API_TOKEN")
# JIRA_BASE_URL = os.getenv("JIRA_BASE_URL")

# auth = HTTPBasicAuth(EMAIL, API_TOKEN)
# headers = {"Accept": "application/json"}

# # Load similarity model
# model = SentenceTransformer("all-MiniLM-L6-v2")

# # ---------------------------
# # JIRA API session with retries
# # ---------------------------
# session = requests.Session()
# retries = Retry(
#     total=5,
#     backoff_factor=1,
#     status_forcelist=[429, 500, 502, 503, 504],
#     allowed_methods=["GET"]
# )
# adapter = HTTPAdapter(max_retries=retries)
# session.mount("https://", adapter)
# session.mount("http://", adapter)

# # Cache for fetched issues
# issue_cache = {}

# # ---------------------------
# # Robust fetch_issue function
# # ---------------------------
# def fetch_issue(issue_key):
#     if issue_key in issue_cache:
#         return issue_cache[issue_key]

#     url = f"{JIRA_BASE_URL}/rest/api/3/issue/{issue_key}"

#     try:
#         response = session.get(url, headers=headers, auth=auth, timeout=15)
#         response.raise_for_status()
#     except requests.exceptions.RequestException as e:
#         print(f"[WARN] Could not fetch {issue_key}: {e}")
#         return None

#     data = response.json()
#     issue_cache[issue_key] = data
#     time.sleep(0.2)  # avoid rate limit

#     return data

# # ---------------------------
# # Text cleaning
# # ---------------------------
# def clean_text(text):
#     if not text:
#         return ""
#     text = str(text).lower().strip()
#     text = re.sub(r"\s+", " ", text)
#     text = re.sub(r"[^a-z0-9 ]", "", text)
#     return text

# # ---------------------------
# # Similarity matching using epic summary
# # ---------------------------
# def get_epic_by_similarity(epic_df, text):
#     epic_summaries = [clean_text(x) for x in epic_df["Summary"].fillna("")]
#     epic_keys = epic_df["Issue key"].tolist()

#     summary_embeddings = model.encode(epic_summaries)
#     query_embedding = model.encode(clean_text(text))

#     similarities = util.cos_sim(query_embedding, summary_embeddings)[0]
#     best_idx = similarities.argmax().item()
#     best_score = similarities[best_idx].item()

#     if best_score > 0.40:  # lower threshold
#         return epic_keys[best_idx]

#     return None

# # ---------------------------
# # Full Logic: Parent → Linked → Similarity
# # ---------------------------
# def get_epic_id(issue_key, epic_df):
#     issue = fetch_issue(issue_key)
#     if not issue:
#         return None, None

#     fields = issue.get("fields", {})

#     # Parent
#     parent = fields.get("parent")
#     if parent:
#         return parent.get("key"), "parent"

#     # Linked issues
#     for link in fields.get("issuelinks", []):
#         linked_issue = link.get("inwardIssue") or link.get("outwardIssue")
#         if linked_issue:
#             linked_key = linked_issue.get("key")
#             linked_full = fetch_issue(linked_key)

#             if linked_full:
#                 linked_parent = linked_full.get("fields", {}).get("parent")
#                 if linked_parent:
#                     return linked_parent.get("key"), "linked"

#     # Similarity
#     combined = f"{fields.get('summary','')} {fields.get('description','')}"
#     epic_key = get_epic_by_similarity(epic_df, combined)

#     if epic_key:
#         return epic_key, "similarity"

#     return None, None

# # ---------------------------
# # Streamlit UI
# # ---------------------------
# st.title("JIRA Epic ID Auto-Updater")

# uploaded_file = st.file_uploader("Upload TASK Excel", type=["xlsx"])
# epic_upload = st.file_uploader("Upload EPICS Excel (Issue key, Issue id, Issue Type, Summary)", type=["xlsx"])

# if uploaded_file and epic_upload:

#     df = pd.read_excel(uploaded_file)
#     epic_df = pd.read_excel(epic_upload)

#     # Strip column name spaces
#     df.columns = df.columns.str.strip()
#     epic_df.columns = epic_df.columns.str.strip()

#     # Required columns
#     required_task_cols = ["Issue Type", "EpicID", "TaskName", "Summary", "Description"]
#     required_epic_cols = ["Issue key", "Issue id", "Issue Type", "Summary"]

#     missing_task = [c for c in required_task_cols if c not in df.columns]
#     missing_epic = [c for c in required_epic_cols if c not in epic_df.columns]

#     if missing_task:
#         st.error(f"Task Excel is missing required columns: {', '.join(missing_task)}")
#         st.stop()

#     if missing_epic:
#         st.error(f"Epics Excel is missing required columns: {', '.join(missing_epic)}")
#         st.stop()

#     df["EpicID"] = df["EpicID"].astype("string")

#     status_placeholder = st.empty()
#     progress_placeholder = st.empty()

#     status_placeholder.info("Processing… please wait")
#     progress = progress_placeholder.progress(0)

#     color_tracker = []

#     # Process rows
#     for idx, row in df.iterrows():

#         current_epic = row["EpicID"]

#         if pd.isna(current_epic) or current_epic in ["0", "", None]:
#             jira_id = row["TaskName"]

#             try:
#                 epic_id, scenario = get_epic_id(jira_id, epic_df)
#             except Exception as e:
#                 print(f"[WARN] Error processing {jira_id}: {e}")
#                 epic_id, scenario = None, None

#             if epic_id:
#                 df.at[idx, "EpicID"] = epic_id
#                 color_tracker.append(scenario)
#             else:
#                 color_tracker.append(None)
#         else:
#             color_tracker.append(None)

#         progress.progress((idx + 1) / len(df))

#     # Excel output
#     temp_output = io.BytesIO()
#     df.to_excel(temp_output, index=False)
#     temp_output.seek(0)

#     wb = load_workbook(temp_output)
#     ws = wb.active

#     green = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
#     blue = PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid")
#     yellow = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

#     # ---------------------------
#     # Find EpicID column
#     # ---------------------------
#     epicid_col = None
#     for col in range(1, ws.max_column + 1):
#         if ws.cell(row=1, column=col).value == "EpicID":
#             epicid_col = col
#             break

#     # ---------------------------
#     # Apply colors to EpicID column
#     # ---------------------------
#     for i, scenario in enumerate(color_tracker, start=2):
#         if scenario and epicid_col:
#             cell = ws.cell(row=i, column=epicid_col)

#             if scenario == "parent":
#                 cell.fill = green
#             elif scenario == "linked":
#                 cell.fill = blue
#             elif scenario == "similarity":
#                 cell.fill = yellow

#     final_output = io.BytesIO()
#     wb.save(final_output)
#     final_output.seek(0)

#     st.download_button(
#         label="Download Updated Excel",
#         data=final_output,
#         file_name="jira_tasks_updated.xlsx",
#         mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
#     )

#     status_placeholder.success("Done!")



# -----------------------------------------------------------------------------------------------
# import streamlit as st
# import pandas as pd
# import requests
# from requests.auth import HTTPBasicAuth
# import os
# import io
# from dotenv import load_dotenv
# from sentence_transformers import SentenceTransformer, util
# from openpyxl import load_workbook
# from openpyxl.styles import PatternFill
# import re
# import time
# from requests.adapters import HTTPAdapter, Retry

# # ---------------------------
# # Load environment variables
# # ---------------------------
# load_dotenv()
# EMAIL = os.getenv("JIRA_EMAIL")
# API_TOKEN = os.getenv("JIRA_API_TOKEN")
# JIRA_BASE_URL = os.getenv("JIRA_BASE_URL")

# auth = HTTPBasicAuth(EMAIL, API_TOKEN)
# headers = {"Accept": "application/json"}

# # Load similarity model
# model = SentenceTransformer("all-MiniLM-L6-v2")

# # ---------------------------
# # JIRA API session with retries
# # ---------------------------
# session = requests.Session()
# retries = Retry(
#     total=5,
#     backoff_factor=1,
#     status_forcelist=[429, 500, 502, 503, 504],
#     allowed_methods=["GET"]
# )
# adapter = HTTPAdapter(max_retries=retries)
# session.mount("https://", adapter)
# session.mount("http://", adapter)

# issue_cache = {}

# def fetch_issue(issue_key):
#     if issue_key in issue_cache:
#         return issue_cache[issue_key]
#     url = f"{JIRA_BASE_URL}/rest/api/3/issue/{issue_key}"
#     try:
#         response = session.get(url, headers=headers, auth=auth, timeout=15)
#         response.raise_for_status()
#     except requests.exceptions.RequestException as e:
#         print(f"[WARN] Could not fetch {issue_key}: {e}")
#         return None
#     data = response.json()
#     issue_cache[issue_key] = data
#     time.sleep(0.2)
#     return data

# def clean_text(text):
#     if not text:
#         return ""
#     text = str(text).lower().strip()
#     text = re.sub(r"\s+", " ", text)
#     text = re.sub(r"[^a-z0-9 ]", "", text)
#     return text

# def get_epic_by_similarity(epic_df, text):
#     epic_summaries = [clean_text(x) for x in epic_df["Summary"].fillna("")]
#     epic_keys = epic_df["Issue key"].tolist()
#     summary_embeddings = model.encode(epic_summaries)
#     query_embedding = model.encode(clean_text(text))
#     similarities = util.cos_sim(query_embedding, summary_embeddings)[0]
#     best_idx = similarities.argmax().item()
#     best_score = similarities[best_idx].item()
#     if best_score > 0.40:
#         return epic_keys[best_idx]
#     return None

# def get_epic_id(issue_key, epic_df):
#     issue = fetch_issue(issue_key)
#     if not issue:
#         return None, None
#     fields = issue.get("fields", {})
#     parent = fields.get("parent")
#     if parent:
#         return parent.get("key"), "parent"
#     for link in fields.get("issuelinks", []):
#         linked_issue = link.get("inwardIssue") or link.get("outwardIssue")
#         if linked_issue:
#             linked_key = linked_issue.get("key")
#             linked_full = fetch_issue(linked_key)
#             if linked_full:
#                 linked_parent = linked_full.get("fields", {}).get("parent")
#                 if linked_parent:
#                     return linked_parent.get("key"), "linked"
#     combined = f"{fields.get('summary','')} {fields.get('description','')}"
#     epic_key = get_epic_by_similarity(epic_df, combined)
#     if epic_key:
#         return epic_key, "similarity"
#     return None, None

# # ---------------------------
# # Streamlit UI Styling
# # ---------------------------
# st.set_page_config(
#     page_title="JIRA Epic Auto-Updater",
#     page_icon="🛠️",
#     layout="wide",
# )

# st.markdown(
#     """
#     <style>
#     .stApp {
#         background-color: black;
#         color: white;
#     }
#     .big-font { font-size:28px !important; font-weight:600; color:#00ffff; }
#     .highlight { background-color:#1f1f1f; padding:10px; border-radius:5px; color:white; }
#     .download-btn {background-color:#00ffff;color:black;font-weight:bold;}
#     .stProgress > div > div > div > div {
#         background-color: #00ffff;
#     }
#     </style>
#     """, unsafe_allow_html=True
# )

# st.markdown('<p class="big-font">🚀 JIRA Epic ID Auto-Updater</p>', unsafe_allow_html=True)
# st.markdown('<div class="highlight">Upload your Task and Epic Excel files to automatically map missing Epic IDs with AI support.</div>', unsafe_allow_html=True)

# # Uploads
# col1, col2 = st.columns(2)
# with col1:
#     uploaded_file = st.file_uploader("📄 Upload TASK Excel", type=["xlsx"])
# with col2:
#     epic_upload = st.file_uploader("📄 Upload EPICS Excel", type=["xlsx"])

# if uploaded_file and epic_upload:
#     df = pd.read_excel(uploaded_file)
#     epic_df = pd.read_excel(epic_upload)
#     df.columns = df.columns.str.strip()
#     epic_df.columns = epic_df.columns.str.strip()

#     required_task_cols = ["Issue Type", "EpicID", "TaskName", "Summary", "Description"]
#     required_epic_cols = ["Issue key", "Issue id", "Issue Type", "Summary"]

#     missing_task = [c for c in required_task_cols if c not in df.columns]
#     missing_epic = [c for c in required_epic_cols if c not in epic_df.columns]

#     if missing_task:
#         st.error(f"Task Excel is missing: {', '.join(missing_task)}")
#         st.stop()
#     if missing_epic:
#         st.error(f"Epic Excel is missing: {', '.join(missing_epic)}")
#         st.stop()

#     df["EpicID"] = df["EpicID"].astype("string")

#     status_container = st.container()
#     progress_container = st.container()

#     status_container.info("Processing… please wait")
#     progress_bar = progress_container.progress(0)

#     color_tracker = []

#     for idx, row in df.iterrows():
#         current_epic = row["EpicID"]
#         if pd.isna(current_epic) or current_epic in ["0", "", None]:
#             jira_id = row["TaskName"]
#             try:
#                 epic_id, scenario = get_epic_id(jira_id, epic_df)
#             except Exception as e:
#                 print(f"[WARN] Error: {e}")
#                 epic_id, scenario = None, None
#             if epic_id:
#                 df.at[idx, "EpicID"] = epic_id
#                 color_tracker.append(scenario)
#             else:
#                 color_tracker.append(None)
#         else:
#             color_tracker.append(None)
#         progress_bar.progress((idx + 1) / len(df))

#     # Excel output
#     temp_output = io.BytesIO()
#     df.to_excel(temp_output, index=False)
#     temp_output.seek(0)

#     wb = load_workbook(temp_output)
#     ws = wb.active

#     green = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
#     blue = PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid")
#     yellow = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

#     epicid_col = None
#     for col in range(1, ws.max_column + 1):
#         if ws.cell(row=1, column=col).value == "EpicID":
#             epicid_col = col
#             break

#     for i, scenario in enumerate(color_tracker, start=2):
#         if scenario and epicid_col:
#             cell = ws.cell(row=i, column=epicid_col)
#             if scenario == "parent":
#                 cell.fill = green
#             elif scenario == "linked":
#                 cell.fill = blue
#             elif scenario == "similarity":
#                 cell.fill = yellow

#     final_output = io.BytesIO()
#     wb.save(final_output)
#     final_output.seek(0)

#     st.success("✅ Processing complete!")
#     st.download_button(
#         label="📥 Download Updated Excel",
#         data=final_output,
#         file_name="jira_tasks_updated.xlsx",
#         mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
#         use_container_width=True,
#     )

#     with st.expander("💡 Instructions / Notes"):
#         st.markdown("""
#         - Green = EpicID from Parent  
#         - Blue = EpicID from Linked Issue  
#         - Yellow = EpicID from Similarity Matching  
#         - This tool automatically maps missing Epic IDs and highlights the scenario.
#         """)


# ------------------
import streamlit as st
import pandas as pd
import requests
from requests.auth import HTTPBasicAuth
import os
import io
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer, util
from openpyxl import load_workbook
from openpyxl.styles import PatternFill
import re
import time
from requests.adapters import HTTPAdapter, Retry

# ---------------------------
# Load environment variables
# ---------------------------
load_dotenv()
EMAIL = os.getenv("JIRA_EMAIL")
API_TOKEN = os.getenv("JIRA_API_TOKEN")
JIRA_BASE_URL = os.getenv("JIRA_BASE_URL")

auth = HTTPBasicAuth(EMAIL, API_TOKEN)
headers = {"Accept": "application/json"}

# ---------------------------
# Load SentenceTransformer safely
# ---------------------------
try:
    model = SentenceTransformer("all-MiniLM-L12-v2", device="cpu")
except OSError as e:
    st.error("⚠️ Memory error while loading the model. Try increasing your paging file or using a machine with more RAM.")
    st.stop()

# ---------------------------
# JIRA API session with retries
# ---------------------------
session = requests.Session()
retries = Retry(
    total=5,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET"]
)
adapter = HTTPAdapter(max_retries=retries)
session.mount("https://", adapter)
session.mount("http://", adapter)

issue_cache = {}

def fetch_issue(issue_key):
    if issue_key in issue_cache:
        return issue_cache[issue_key]
    url = f"{JIRA_BASE_URL}/rest/api/3/issue/{issue_key}"
    try:
        response = session.get(url, headers=headers, auth=auth, timeout=15)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"[WARN] Could not fetch {issue_key}: {e}")
        return None
    data = response.json()
    issue_cache[issue_key] = data
    time.sleep(0.2)
    return data

def clean_text(text):
    if not text:
        return ""
    text = str(text).lower().strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^a-z0-9 ]", "", text)
    return text

def encode_in_batches(texts, batch_size=32):
    embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i+batch_size]
        batch_emb = model.encode(batch)
        embeddings.extend(batch_emb)
    return embeddings

def get_epic_by_similarity(epic_df, text):
    epic_summaries = [clean_text(x) for x in epic_df["Summary"].fillna("")]
    epic_keys = epic_df["Issue key"].tolist()
    summary_embeddings = encode_in_batches(epic_summaries, batch_size=32)
    query_embedding = model.encode(clean_text(text))
    similarities = util.cos_sim(query_embedding, summary_embeddings)[0]
    best_idx = similarities.argmax().item()
    best_score = similarities[best_idx].item()
    if best_score > 0.40:
        return epic_keys[best_idx]
    return None

def get_epic_id(issue_key, epic_df):
    issue = fetch_issue(issue_key)
    if not issue:
        return None, None
    fields = issue.get("fields", {})

    parent = fields.get("parent")
    if parent:
        return parent.get("key"), "parent"

    for link in fields.get("issuelinks", []):
        linked_issue = link.get("inwardIssue") or link.get("outwardIssue")
        if linked_issue:
            linked_key = linked_issue.get("key")
            linked_full = fetch_issue(linked_key)
            if linked_full:
                linked_parent = linked_full.get("fields", {}).get("parent")
                if linked_parent:
                    return linked_parent.get("key"), "linked"

    combined = f"{fields.get('summary','')} {fields.get('description','')}"
    epic_key = get_epic_by_similarity(epic_df, combined)
    if epic_key:
        return epic_key, "similarity"

    return None, None

# ---------------------------
# Streamlit UI Styling
# ---------------------------
st.set_page_config(
    page_title="JIRA Epic Auto-Updater",
    page_icon="🛠️",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp { background-color: #000000; color: #e0e0e0; }
    .header { font-size: 36px; font-weight: 700; background: linear-gradient(90deg, #00ffff, #ff00ff); -webkit-background-clip: text; color: transparent; text-align:center; }
    .card { background-color: #1f1f1f; padding:20px; border-radius:15px; margin-bottom:20px; }
    .stButton>button { background-color:#00ffff;color:black;font-weight:bold;border-radius:10px; height:50px; }
    .stProgress>div>div>div>div { background-color:#00ffff; }
    .dataframe th { background-color: #333; color: #00ffff; }
    </style>
    """, unsafe_allow_html=True
)

st.markdown('<p class="header">🚀 JIRA Epic ID Auto-Updater</p>', unsafe_allow_html=True)
st.markdown('<div class="card">Upload your Task and Epic Excel files to automatically map missing Epic IDs with AI support.</div>', unsafe_allow_html=True)

# Upload Section
col1, col2 = st.columns(2)
with col1:
    uploaded_file = st.file_uploader("📄 Upload TASK Excel", type=["xlsx"])
with col2:
    epic_upload = st.file_uploader("📄 Upload EPICS Excel", type=["xlsx"])

# Preview Uploaded Files
if uploaded_file:
    st.markdown('<div class="card">Preview TASK Excel</div>', unsafe_allow_html=True)
    st.dataframe(pd.read_excel(uploaded_file), use_container_width=True)

if epic_upload:
    st.markdown('<div class="card">Preview EPICS Excel</div>', unsafe_allow_html=True)
    st.dataframe(pd.read_excel(epic_upload), use_container_width=True)

# Process Files
if uploaded_file and epic_upload:
    df = pd.read_excel(uploaded_file)
    epic_df = pd.read_excel(epic_upload)
    df.columns = df.columns.str.strip()
    epic_df.columns = epic_df.columns.str.strip()

    required_task_cols = ["Issue Type", "EpicID", "TaskName", "Summary", "Description"]
    required_epic_cols = ["Issue key", "Issue id", "Issue Type", "Summary"]

    missing_task = [c for c in required_task_cols if c not in df.columns]
    missing_epic = [c for c in required_epic_cols if c not in epic_df.columns]

    if missing_task:
        st.error(f"Task Excel is missing: {', '.join(missing_task)}")
        st.stop()
    if missing_epic:
        st.error(f"Epic Excel is missing: {', '.join(missing_epic)}")
        st.stop()

    df["EpicID"] = df["EpicID"].astype("string")

    status_container = st.container()
    progress_bar = st.progress(0)
    color_tracker = []

    for idx, row in df.iterrows():
        current_epic = row["EpicID"]
        if pd.isna(current_epic) or current_epic in ["0", "", None]:
            jira_id = row["TaskName"]
            try:
                epic_id, scenario = get_epic_id(jira_id, epic_df)
            except Exception:
                epic_id, scenario = None, None
            if epic_id:
                df.at[idx, "EpicID"] = epic_id
                color_tracker.append(scenario)
            else:
                color_tracker.append(None)
        else:
            color_tracker.append(None)

        progress_bar.progress((idx + 1) / len(df))

    # Excel Output
    temp_output = io.BytesIO()
    df.to_excel(temp_output, index=False)
    temp_output.seek(0)

    wb = load_workbook(temp_output)
    ws = wb.active

    green = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    blue = PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid")
    yellow = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

    epicid_col = None
    for col in range(1, ws.max_column + 1):
        if ws.cell(row=1, column=col).value == "EpicID":
            epicid_col = col
            break

    for i, scenario in enumerate(color_tracker, start=2):
        if scenario and epicid_col:
            cell = ws.cell(row=i, column=epicid_col)
            if scenario == "parent":
                cell.fill = green
            elif scenario == "linked":
                cell.fill = blue
            elif scenario == "similarity":
                cell.fill = yellow

    final_output = io.BytesIO()
    wb.save(final_output)
    final_output.seek(0)

    st.success("✅ Processing complete!")
    st.download_button(
        label="📥 Download Updated Excel",
        data=final_output,
        file_name="jira_tasks_updated.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

    with st.expander("💡 Instructions / Notes"):
        st.markdown("""
        - Green = EpicID from Parent  
        - Blue = EpicID from Linked Issue  
        - Yellow = EpicID from Similarity Matching  
        - This tool automatically maps missing Epic IDs and highlights the scenario.
        """)
