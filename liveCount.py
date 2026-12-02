import streamlit as st
import requests
import base64
import time
import regex as re
from datetime import datetime
from streamlit_autorefresh import st_autorefresh
import toml

# config = toml.load('secret.toml')
config = st.secrets


st.session_state.valleyCC = False
st.session_state.valleyIC = False
st.session_state.valleyERT = False
st.session_state.verseCC = False
st.session_state.verseIC = False
st.session_state.verseERT = False


st.set_page_config(page_title="Addverb Live Emp Count", layout="wide", page_icon="https://addverb.com/wp-content/themes/onepress-child/assets/images/favicon.ico")

# Emergency Response Team members per site.
# Each entry: {"Employee ID": "...", "Name": "...", "Team": "..."}
ERT_COLUMNS = ["Employee ID", "Name", "Team"]


def _team(team, members):
    return [{"Employee ID": emp_id, "Name": name, "Team": team} for emp_id, name in members]


ERT_MEMBERS = {
    "valley": (
        _team("Fire Fighting Team", [
            ("1172", "Viridhar"),
            ("1230", "Gurmukh"),
            ("1497", "Jagdish Arya"),
            ("1527", "Sandeep Gautam"),
            ("1492", "Piyush Pandey"),
            ("1554", "Shankar Singh"),
        ])
        + _team("Emergency Evacuation Team", [
            ("1441", "Aman Thakur"),
            ("1006", "Abhishek Garg"),
            ("1482", "Sonali Kumari"),
            ("1741", "Sikha Singh"),
            ("1444", "Abhinav Mishra"),
            ("1999", "Nirbhay Upadhyay"),
            ("1635", "Neeraj Tiwari"),
        ])
        + _team("First Aider Team", [
            ("2266", "Jaskiran Narula"),
            ("1655", "Poulomi Bhakta"),
            ("2363", "Dilip Kumar Singh"),
            ("1453", "Rishabh Jain"),
            ("2883", "Divij Goel"),
            ("2603", "Sejal"),
        ])
    ),
    "verse": (
        _team("Fire Fighting Team", [
            ("2130", "Krishan Kumar"),
            ("1240", "Abhishek Chauhan"),
            ("1760", "Arun Tewatiya"),
            ("2529", "Atul Singh"),
            ("2067", "Abhilash"),
        ])
        + _team("Emergency Evacuation Team", [
            ("1296", "Manshi Singh"),
            ("1313", "Sunder Saw"),
            ("ADM29", "Arvind Swarup"),
            ("1837", "Rani Kumari"),
            ("1414", "Dinesh"),
            ("2238", "Vishal Kumar"),
            ("1392", "Rashmiranjan Bahera"),
            ("2708", "Shivam Dubey"),
            ("1407", "Vishal Vishal"),
        ])
        + _team("First Aider Team", [
            ("2051", "Raghunath Gaud"),
            ("2039", "Vikash Kumar"),
            ("3037", "Aman Dixit"),
            ("1475", "Ramanuj Yadav"),
            ("2462", "Hritik Raj"),
            ("3122", "Gaurav Maurya"),
            ("1837", "Rani Kumari"),
        ])
    ),
}
ERT_SITE_NAMES = {"valley": "Bot Valley", "verse": "Bot Verse"}

# Live in/out status of each ERT member, keyed by site then employee ID (False until they punch in)
ert_status = {
    site_key: {m["Employee ID"]: False for m in members}
    for site_key, members in ERT_MEMBERS.items()
}

ERT_BUTTON_STYLE = (
    "display:inline-block; padding:2px 8px; margin-left:6px; background:#ee3124; color:white; "
    "border-radius:4px; text-decoration:none; font-size:0.7vw; font-weight:bold; white-space:nowrap;"
)


def _close_ert_dialog():
    if "ert" in st.query_params:
        del st.query_params["ert"]


def _make_dialog(title):
    # Use on_dismiss when the installed Streamlit supports it, so closing via "X" clears the URL param
    # (otherwise the 5s auto-refresh would reopen the popup).
    dialog = getattr(st, "dialog", None) or st.experimental_dialog
    try:
        return dialog(title, width="large", on_dismiss=_close_ert_dialog)
    except TypeError:
        return dialog(title, width="large")


def show_ert_dialog(site_key):
    @_make_dialog(f"{ERT_SITE_NAMES[site_key]} - Emergency Response Team")
    def _dialog():
        members = [
            {**m, "Status": ert_status[site_key].get(m["Employee ID"], False)}
            for m in ERT_MEMBERS.get(site_key, [])
        ]
        if members:
            st.dataframe(
                members,
                column_order=ERT_COLUMNS + ["Status"],
                hide_index=True,
                use_container_width=True,
            )
        else:
            st.info("Employee list not added yet.")
        if st.button("Close", key=f"close_ert_{site_key}"):
            _close_ert_dialog()
            st.rerun()

    _dialog()

def get_count_by_device_prefix():
    
    username = config["api"]["username"]
    password = config["api"]["password"]

    today_str = datetime.now().strftime("%d%m%Y")

    start_time = today_str + "000000"
    end_time = today_str + "235959"

    print("start time and end time - ", start_time, " ", end_time)

    count_api = f"https://addverbacs.matrixvyom.com/api.svc/v2/event-ta?action=get;date-range={start_time}-{end_time};field-name=userid,edate,device_name,etime,entryexittype"

    # count_api = "https://addverbacs.matrixvyom.com/api.svc/v2/event-ta?action=get;date-range=11082025000000-11082025235959;field-name=userid,edate,device_name,etime,entryexittype"

    auth_string = f"{username}:{password}"
    base64_auth = base64.b64encode(auth_string.encode()).decode()
    headers = {"Authorization": f"Basic {base64_auth}"}

    response = requests.get(count_api, headers=headers, timeout=10)
    raw_res = response.text
    return parse_and_count_by_device_prefix(raw_res)

def parse_and_count_by_device_prefix(raw_text):

    lines = raw_text.strip().split("\n")
    location_counts = {}

    for i in range(1, len(lines)):
        parts = lines[i].split("|")
        # parts = re.split(r"\|", lines[i])
        # print("[parts = ]", parts)
        if len(parts) < 6:
            continue

        user_id = parts[0]
        device_name = parts[2]
        entry_exit_type = parts[4]

        if device_name.startswith("Bot Valley"):
            if user_id.startswith("APP"):
                prefix = "Bot Valley APP"
            elif user_id.startswith("AD"):
                prefix = "Bot Valley AD"
            elif user_id.startswith("CN"):
                prefix = "Bot Valley CN"
            elif user_id[0].isdigit() or user_id.startswith("I"):
                prefix = "Bot Valley Emp"
            else:
                prefix = "Bot Valley"

        elif device_name.startswith("Pune"):
            prefix = "Pune"

        elif device_name.startswith("Bot Verse"):
            if user_id.startswith("APP"):
                prefix = "Bot Verse APP"
            elif user_id.startswith("AD"):
                prefix = "Bot Verse AD"
            elif user_id.startswith("CN") or user_id.startswith("Cn"):
                prefix = "Bot Verse CN"
            elif user_id[0].isdigit() or user_id.startswith("I"):
                prefix = "Bot Verse Emp"
            else:
                prefix = "Bot Verse"

        elif device_name.startswith("Skymark"):
            prefix = "Skymark"
        else:
            prefix = "Other"

        if device_name.startswith("Bot Valley"):
            if user_id == '1383':
                if entry_exit_type == '0':
                    st.session_state.valleyCC = True
                else:
                    st.session_state.valleyCC = False 

            if user_id == '1413':
                if entry_exit_type == '0':
                    st.session_state.valleyIC = True
                else:
                    st.session_state.valleyIC = False

            if user_id == '1818':
                if entry_exit_type == '0':
                    st.session_state.valleyERT = True
                else:
                    st.session_state.valleyERT = False 

        if device_name.startswith("Bot Verse"):
            if user_id == '3117':
                if entry_exit_type == '0':
                    st.session_state.verseCC = True
                else:
                    st.session_state.verseCC = False 

            if user_id == '1125':
                if entry_exit_type == '0':
                    st.session_state.verseIC = True
                else:
                    st.session_state.verseIC = False

            if user_id == '2612':
                if entry_exit_type == '0':
                    st.session_state.verseERT = True
                else:
                    st.session_state.verseERT = False 


        # Track in/out status of every ERT member (same rule as CC/IC: last punch on that site wins)
        for site_key in ("valley", "verse"):
            if device_name.startswith(ERT_SITE_NAMES[site_key]) and user_id in ert_status[site_key]:
                ert_status[site_key][user_id] = entry_exit_type == '0'

        delta = 1 if entry_exit_type == "0" else -1
        location_counts[prefix] = location_counts.get(prefix, 0) + delta

    return location_counts

try:
    counts = get_count_by_device_prefix()
except Exception as e:
    st.error(f"Error fetching data: {e}")
    st.stop()

bot_valley_total = sum(v for k, v in counts.items() if k.startswith("Bot Valley"))
bot_valley_app = sum(v for k, v in counts.items() if k.startswith("Bot Valley APP"))
bot_valley_ad = sum(v for k, v in counts.items() if k.startswith("Bot Valley AD"))
bot_valley_cn = sum(v for k, v in counts.items() if k.startswith("Bot Valley CN"))
bot_valley_contractual = bot_valley_cn + bot_valley_ad + bot_valley_app
bot_valley_emp = sum(v for k, v in counts.items() if k.startswith("Bot Valley Emp"))
bot_verse_total = sum(v for k, v in counts.items() if k.startswith("Bot Verse"))
bot_verse_app = sum(v for k, v in counts.items() if k.startswith("Bot Verse APP"))
bot_verse_ad = sum(v for k, v in counts.items() if k.startswith("Bot Verse AD"))
bot_verse_cn = sum(v for k, v in counts.items() if k.startswith("Bot Verse CN"))
bot_verse_contractual = bot_verse_cn + bot_verse_ad + bot_verse_app
bot_verse_emp = sum(v for k, v in counts.items() if k.startswith("Bot Verse Emp"))
skymark_total = counts.get("Skymark", 0)
pune_total = counts.get("Pune", 0)


cards = [
    {"title": "Bot Valley", "count": bot_valley_total, "img": "https://addverb.com/wp-content/uploads/2023/05/Noida-Headquaters.jpg"},
    {"title": "Bot Verse", "count": bot_verse_total, "img": "https://addverb.com/wp-content/uploads/2024/02/bot-verse-building-photo-1-1-1024x567.jpg"},
    # {"title": "Skymark", "count": skymark_total, "img": "https://cdn-icons-png.flaticon.com/512/619/619034.png"},
    # {"title": "Pune", "count": pune_total, "img": "https://cdn-icons-png.flaticon.com/512/684/684908.png"},
]

# Pause auto-refresh while an ERT popup is open; each refresh would close and reopen the dialog (flicker).
# It resumes as soon as the popup is closed (the "ert" URL param is removed).
if st.query_params.get("ert") not in ERT_SITE_NAMES:
    st_autorefresh(interval=5000)


st.markdown(
    f"""
    <div style="width:100%; background:#ee3124;margin-top:-4%; margin-bottom:3%;display:flex; height:10vh;">
        <img style="width:15vw; margin:auto; filter: brightness(0) invert(1);" src="https://addverb.com/wp-content/uploads/2024/07/Addverb-Logo-small.png">
    </div>
    """,
    unsafe_allow_html=True
)

st.markdown(
            f"""
            <div style="
                display: flex;
                align-items: center;
                background: white;
                padding: 15px;
                border-radius: 12px;
                background: white;
                box-shadow: 0 5px 20px rgba(255, 153, 139, 0.4);
                text-align: center;
                width:100%;
                margin:auto;
                margin-bottom:3%;
                justify-content:space-between;
            ">
                <img src="{cards[0]['img']}" style="width:30%; height:30vh; object-fit:cover; border-radius: 8px;">
                <div style="width:35%;">
                    <div style="display:flex; flex-direction:column; justify-content:center; align-items:center; margin-bottom:3vh" >
                        <p style="color: #343434; font-weight:bold; font-size: 1.2vw; margin:0; text-transform: uppercase; letter-spacing: 0.5px;">Bot Valley Total</p>
                        <p style="font-size: 2vw; font-weight: bold; color: #ee3124; margin:5px 0 0 0;">{bot_valley_total}</p>
                    </div>
                    <div style="display:flex; flex-direction:row; justify-content:space-evenly; align-items:center;" >
                        <div style="display:flex; flex-direction:column; justify-content:center; align-items:center;" >
                            <p style="color: #343434;font-weight:650; line-height:1vw; font-size: 1vw; margin:0; text-transform: uppercase; letter-spacing: 0.5px;">Bot Valley <br> Employees</p>
                            <p style="font-size: 2vw; font-weight: bold; color: #ee3124; margin:5px 0 0 0;">{bot_valley_emp}</p>
                        </div>
                        <div style="display:flex; flex-direction:column; justify-content:center; align-items:center;" >
                            <p style="color: #343434;font-weight:650; line-height:1vw; font-size: 1vw; margin:0; text-transform: uppercase; letter-spacing: 0.5px;">Bot Valley <br> Apprentice</p>
                            <p style="font-size: 2vw; font-weight: bold; color: #ee3124; margin:5px 0 0 0;">{bot_valley_app}</p>
                        </div>  
                        <div style="display:flex; flex-direction:column; justify-content:center; align-items:center;" >
                            <p style="color: #343434;font-weight:650; line-height:1vw; font-size: 1vw; margin:0; text-transform: uppercase; letter-spacing: 0.5px;">Bot Valley <br> Admin</p>
                            <p style="font-size: 2vw; font-weight: bold; color: #ee3124; margin:5px 0 0 0;">{bot_valley_ad}</p>
                        </div>  
                        <div style="display:flex; flex-direction:column; justify-content:center; align-items:center;" >
                            <p style="color: #343434;font-weight:650; line-height:1vw; font-size: 1vw; margin:0; text-transform: uppercase; letter-spacing: 0.5px;">Bot Valley <br> Contractual</p>
                            <p style="font-size: 2vw; font-weight: bold; color: #ee3124; margin:5px 0 0 0;">{bot_valley_cn}</p>
                        </div>  
                    </div>
                </div>
                <div>
                    <table style="color:black; border:1px solid black; font-size:0.8vw;">
                        <tr>
                            <th style="color:#ee3124; border:1px solid red;" >Role</th>
                            <th style="color:#ee3124; border:1px solid red;" >Name</th>
                            <th style="color:#ee3124; border:1px solid red;" >Phone</th>
                            <th style="color:#ee3124; border:1px solid red;" >Status</th>
                        </tr>
                        <tr>
                            <td style="color:#343434; border:1px solid black; font-weight:bold;" >Communication Coordinator</td>
                            <td style="color:#343434; border:1px solid black;" >Vedant Pratap Singh</td>
                            <td style="color:#343434; border:1px solid black;" >8685843373</td>
                            <td style="color:#343434; border:1px solid black;font-weight:bold;" >{st.session_state.valleyCC}</td>
                        </tr>
                        <tr>
                            <td style="color:#343434; border:1px solid black;font-weight:bold;" >Incident Controller</td>
                            <td style="color:#343434; border:1px solid black;" >Chinmay Badve</td>
                            <td style="color:#343434; border:1px solid black;" >9978986609</td>
                            <td style="color:#343434; border:1px solid black;font-weight:bold;" > {st.session_state.valleyIC} </td>
                        </tr>
                        <tr>
                            <td style="color:#343434; border:1px solid black;font-weight:bold;" >Emergency Response Team <a href="?ert=valley" target="_self" style="{ERT_BUTTON_STYLE}">View Team</a></td>
                            <td style="color:#343434; border:1px solid black;" >-</td>
                            <td style="color:#343434; border:1px solid black;" >-</td>
                            <td style="color:#343434; border:1px solid black;font-weight:bold;" > {st.session_state.valleyERT} </td>
                        </tr>
                    </table>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )


st.markdown(
            f"""
            <div style="
                display: flex;
                align-items: center;
                background: white;
                padding: 15px;
                border-radius: 12px;
                background: white;
                box-shadow: 0 5px 20px rgba(255, 153, 139, 0.4);
                text-align: center;
                width:100%;
                margin:auto;
                margin-bottom:3%;
                justify-content:space-between;
            ">
                <img src="{cards[1]['img']}" style="width:30%; height:30vh; object-fit:cover; border-radius: 8px;">
                <div style="width:35%;">
                    <div style="display:flex; flex-direction:column; justify-content:center; align-items:center; margin-bottom:3vh" >
                        <p style="color: #343434; font-weight:bold; font-size: 1.2vw; margin:0; text-transform: uppercase; letter-spacing: 0.5px;">Bot Verse Total</p>
                        <p style="font-size: 2vw; font-weight: bold; color: #ee3124; margin:5px 0 0 0;">{bot_verse_total}</p>
                    </div>
                    <div style="display:flex; flex-direction:row; justify-content:space-evenly; align-items:center;" >
                        <div style="display:flex; flex-direction:column; justify-content:center; align-items:center;" >
                            <p style="color: #343434;font-weight:650; line-height:1vw; font-size: 1vw; margin:0; text-transform: uppercase; letter-spacing: 0.5px;">Bot Verse <br> Employees</p>
                            <p style="font-size: 2vw; font-weight: bold; color: #ee3124; margin:5px 0 0 0;">{bot_verse_emp}</p>
                        </div>
                        <div style="display:flex; flex-direction:column; justify-content:center; align-items:center;" >
                            <p style="color: #343434;font-weight:650; line-height:1vw; font-size: 1vw; margin:0; text-transform: uppercase; letter-spacing: 0.5px;">Bot Verse <br> Apprentice</p>
                            <p style="font-size: 2vw; font-weight: bold; color: #ee3124; margin:5px 0 0 0;">{bot_verse_app}</p>
                        </div> 
                        <div style="display:flex; flex-direction:column; justify-content:center; align-items:center;" >
                            <p style="color: #343434;font-weight:650; line-height:1vw; font-size: 1vw; margin:0; text-transform: uppercase; letter-spacing: 0.5px;">Bot Verse <br> Admin</p>
                            <p style="font-size: 2vw; font-weight: bold; color: #ee3124; margin:5px 0 0 0;">{bot_verse_ad}</p>
                        </div>
                        <div style="display:flex; flex-direction:column; justify-content:center; align-items:center;" >
                            <p style="color: #343434;font-weight:650; line-height:1vw; font-size: 1vw; margin:0; text-transform: uppercase; letter-spacing: 0.5px;">Bot Verse <br> Contractual</p>
                            <p style="font-size: 2vw; font-weight: bold; color: #ee3124; margin:5px 0 0 0;">{bot_verse_cn}</p>
                        </div>   
                    </div>
                </div>
                <div>
                    <table style="color:black; border:1px solid black; font-size:0.8vw;">
                        <tr>
                            <th style="color:#ee3124; border:1px solid red;" >Role</th>
                            <th style="color:#ee3124; border:1px solid red;" >Name</th>
                            <th style="color:#ee3124; border:1px solid red;" >Phone</th>
                            <th style="color:#ee3124; border:1px solid red;" >Status</th>
                        </tr>
                        <tr>
                            <td style="color:#343434; border:1px solid black; font-weight:bold;" >Communication Coordinator</td>
                            <td style="color:#343434; border:1px solid black;" >Ritik Kumar</td>
                            <td style="color:#343434; border:1px solid black;" >7292004145</td>
                            <td style="color:#343434; border:1px solid black;font-weight:bold;" >{st.session_state.verseCC}</td>
                        </tr>
                        <tr>
                            <td style="color:#343434; border:1px solid black;font-weight:bold;" >Incident Controller</td>
                            <td style="color:#343434; border:1px solid black;" >Devendra Kumar Yadav</td>
                            <td style="color:#343434; border:1px solid black;" >9039730221</td>
                            <td style="color:#343434; border:1px solid black;font-weight:bold;" > {st.session_state.verseIC} </td>
                        </tr>
                        <tr>
                            <td style="color:#343434; border:1px solid black;font-weight:bold;" >Emergency Response Team <a href="?ert=verse" target="_self" style="{ERT_BUTTON_STYLE}">View Team</a></td>
                            <td style="color:#343434; border:1px solid black;" >-</td>
                            <td style="color:#343434; border:1px solid black;" >-</td>
                            <td style="color:#343434; border:1px solid black;font-weight:bold;" > {st.session_state.verseERT} </td>
                        </tr>
                    </table>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

# Open the ERT popup when a "View Team" button was clicked (?ert=valley / ?ert=verse)
_ert_site = st.query_params.get("ert")
if _ert_site in ERT_SITE_NAMES:
    show_ert_dialog(_ert_site)
