from typing import Optional
import pandas as pd
import re

from bs4 import BeautifulSoup
from urllib.parse import urljoin
from io import StringIO

from octopus_cli.tool.url_safety import validate_url

CTSA_ALLOWED_HOSTS = ("ctsa.utk.com.tw",)


def _safe_ctsa_urljoin(base_url: str, href: str) -> str:
    full_url = urljoin(base_url, href)
    try:
        return validate_url(full_url, allowed_hosts=CTSA_ALLOWED_HOSTS, allowed_schemes=("https",))
    except ValueError:
        return ""


def ctsa_parse_meet_program(content):
    # Parse the second table into a DataFrame
    # columns=[ "序號", "賽程編號", "時間", "項目名稱", "賽制", "單位", "參賽者", "成績", "名次", "狀態", "組次", "水道", "備註"]
    t1 = pd.read_html(StringIO(str(content)), header=0)[0]
    
    # fill 0 to column "積分" if it is NaN
    t1["成績"] = t1["成績"].fillna("")
    t1["名次"] = t1["名次"].fillna("")
    t1["備註"] = t1["備註"].fillna("")
    return t1

def ctsa_parse_meet_program_pagination(content):
    pagination = pd.read_html(StringIO(str(content)), header=0)[0]
    return pagination

def ctsa_parse_meet_html_program(html_content):
    # Parse the HTML content using BeautifulSoup
    soup = BeautifulSoup(html_content, "lxml")

    # Find all tables in the HTML
    tables = soup.find_all("table")

    if len(tables) < 1:
        print("Not enough tables found in the handbook content.")
        return None, None, None

    df_program = ctsa_parse_meet_program(tables[0])
    df_program[["歲級", "項目"]] = df_program["項目名稱"].str.extract(r"([幼兒|國|\d+].*子組)游泳\s([\d]+.*[式|接力])")
    df_program = df_program[
        ["序號", "賽程編號", "歲級", "項目", "賽制", "單位", "參賽者", "組次", "水道"]
    ]

    if len(tables) == 1:
        return (df_program, None, None)
    else:
        # workaround: pagination row in the last row, remove it
        df_program = df_program[:-1]

    # Parse pagination table if exists
    df_pages = ctsa_parse_meet_program_pagination(tables[1])

    form_data = {}
    form = soup.find("form", {"name": "aspnetForm"})
    if form:
        inputs = form.find_all("input")
        form_data = {inp.get("name"): inp.get("value") for inp in inputs if inp.get("name")}

        #  remove following keys from form_data
        if "ctl00$ContentPlaceHolder1$Btn_Search" in form_data:
            del form_data["ctl00$ContentPlaceHolder1$Btn_Search"]
        if "ctl00$ContentPlaceHolder1$Btn_Clear" in form_data:
            del form_data["ctl00$ContentPlaceHolder1$Btn_Clear"]
        if "ctl00$ContentPlaceHolder1$TB_Search_Str" in form_data:
            del form_data["ctl00$ContentPlaceHolder1$TB_Search_Str"]

    return (df_program, df_pages, form_data)


def ctsa_soup_get_meet_link(soup: BeautifulSoup, base_url: str = "https://ctsa.utk.com.tw") -> Optional[str]:
    """
    Args:
        base_url (str): Base URL for relative links (default: https://ctsa.utk.com.tw)

    Example:
        >>> with open('112全國北區B1.html', 'r', encoding='utf-8') as f:
        ...     html_content = f.read()
        >>> link = ctsa_soup_get_meet_link(html_content)
        >>> print(link)
        https://ctsa.utk.com.tw/CTSA_112/public/race/game_data.aspx
    """
    try:
        # Find the link with text "賽事系統"
        game_system_link = soup.find("a", string="賽事系統")
        if game_system_link and game_system_link.get("href"):
            href = game_system_link.get("href")
            # Convert relative URL to absolute URL and enforce CTSA origin
            full_url = _safe_ctsa_urljoin(base_url, href)
            return full_url or None
        else:
            return None

    except Exception as e:
        print(f"Error parsing HTML content: {e}")
        return None


def ctsa_soup_parse_meets(soup, tag_select_name="ctl00$ContentPlaceHolder1$DD_Activity_ID"):
    """Extract the meet ID/name mapping from the selection dropdown.

    Args:
        soup (BeautifulSoup): Parsed meet page soup.
        tag_select_name (str): Name attribute of the meet select element.

    Returns:
        dict[str, str]: Mapping of meet ID to display name.
    """
    select = soup.find("select", {"name": tag_select_name})
    if not select:
        return {}
        
    options = select.find_all("option")
    meets = {}
    for option in options:
        meet_id = option.get("value")
        meet_name = option.text.strip()
        if meet_id and meet_id != "0" and meet_name and meet_name != "請選擇":
            # print(f"{meet_name} = {meet_id}")
            meets[meet_id] = meet_name
    return meets


def ctsa_soup_parse_game_data_form(soup, tag_form_name="aspnetForm"):
    """Collect hidden ASP.NET form values required for POST requests.

    Args:
        soup (BeautifulSoup): Parsed meet page soup.
        tag_form_name (str): Name attribute of the form element.

    Returns:
        dict: Form field names mapped to their values (including ASP.NET hidden fields).
    """
    form = soup.find("form", {"name": tag_form_name})
    form_data = {}
    if form:
        inputs = form.find_all("input")
        form_data = {inp.get("name"): inp.get("value") for inp in inputs if inp.get("name")}
    return form_data


def ctsa_extract_rsid(href: Optional[str]) -> Optional[str]:
    """Extract the race schedule id (``rsid``) from an event link.

    The meet table only renders a visible 「成績報告」 link for some rows, but every
    row's event link looks like ``default.aspx?rsid=2509&Activity_ID=176`` and the
    report page is always ``Report_Score.aspx?id=<rsid>``.
    """
    if not href:
        return None
    m = re.search(r"[?&](?:amp;)?rsid=(\d+)", str(href), flags=re.IGNORECASE)
    return m.group(1) if m else None


def ctsa_soup_parse_meet_events_table(soup, table_id="ctl00_ContentPlaceHolder1_GridView1"):
    """Convert the meet events table into a dataframe with report links.

    Args:
        soup (BeautifulSoup): Parsed meet detail page soup.
        base_url (str): Base URL for constructing absolute event/report links.

    Returns:
        pandas.DataFrame: Event table augmented with event and report URLs.
    """

    meet_link = ctsa_soup_get_meet_link(soup)
    if meet_link:
        print(f"Found meet link: {meet_link}")
    else:
        # Avoid print spam if not strictly necessary, or keep for debugging
        pass
        # print("Meet link not found.")
        meet_link = "https://ctsa.utk.com.tw/CTSA/public/race/game_data.aspx"

    table = soup.find("table", id=table_id)
    if table is None:
        # Fallback: some pages may not use the expected GridView id.
        for candidate in soup.find_all("table"):
            text = candidate.get_text(" ", strip=True)
            if "Report_Score.aspx" in str(candidate) or "賽程編號" in text:
                table = candidate
                break

    if table is None:
        print(
            "No meet events table found (可能尚未公布賽程/成績，或 CTSA 頁面結構已更新)."
        )
        return pd.DataFrame(columns=["賽程編號", "開始時間", "競賽項目", "賽制", "成績報告", "競賽項目url"])

    # read report table to dataframe
    df = pd.read_html(StringIO(str(table)), header=0)[0]

    # Standardize column names (Align terms)
    # 項目 -> 競賽項目 (if 競賽項目 is missing but 項目 exists)
    rename_map = {}
    if "項目" in df.columns and "競賽項目" not in df.columns:
        rename_map["項目"] = "競賽項目"
    
    if rename_map:
        df = df.rename(columns=rename_map)

    # add empty column "競賽項目url", "成績報告"
    if "競賽項目url" not in df.columns:
        df["競賽項目url"] = ""
    if "成績報告" not in df.columns:
        df["成績報告"] = ""
    # rsid: race schedule id
    df["rsid"] = ""

    # iterate over each row in the table, get index and row data
    for i, row in enumerate(table.find_all("tr")):

        # skip first row (header)
        if i == 0:
            continue

        # get all <a> in row
        hrefs = row.find_all("a")
        if len(hrefs) == 0:
            continue

        href_event = hrefs[0].get("href")

        # Prefer explicit report link if present; otherwise derive from rsid.
        href_report = None
        for a in hrefs[1:]:
            h = a.get("href")
            if h and "Report_Score.aspx" in h:
                href_report = h
                break
        if href_report is None and len(hrefs) >= 2 and hrefs[1].get("href"):
            href_report = hrefs[1].get("href")

        rsid = ctsa_extract_rsid(href_event)
        if href_report is None and rsid:
            href_report = f"Report_Score.aspx?id={rsid}"

        # put hrefs[0] to column "競賽項目url" and index i-1 in df
        loc = i - 1
        if href_event:
            df.loc[loc, "競賽項目url"] = _safe_ctsa_urljoin(meet_link, href_event)
        df.loc[loc, "rsid"] = rsid or ""

        # report
        if href_report:
            df.loc[loc, "成績報告"] = _safe_ctsa_urljoin(meet_link, href_report)
        else:
            df.loc[loc, "成績報告"] = ""

    return df


def ctsa_soup_parse_best_record_form(soup, tag_form_name="aspnetForm"):
    """Collect hidden ASP.NET form values required for POST requests.

    Args:
        soup (BeautifulSoup): Parsed best record page soup.
        tag_form_name (str): Name attribute of the form element.

    Returns:
        dict: Form field names mapped to their values (including ASP.NET hidden fields).
    """
    form = soup.find("form", id=tag_form_name)
    if not form:
        form = soup.find("form") # fallback to first form
    form_data = {}
    if form:
        for inp in form.find_all("input"):
            if inp.get("name"):
                form_data[inp.get("name")] = inp.get("value") or ''
        
        for sel in form.find_all("select"):
            name = sel.get("name")
            if name:
                # Find selected option, or fallback to first option
                selected = sel.find("option", selected=True)
                if selected:
                    form_data[name] = selected.get("value") or ''
                else:
                    first = sel.find("option")
                    form_data[name] = first.get("value") or '' if first else ''
                    
    return form_data


def ctsa_soup_parse_best_record_table(soup, activity_name, level_name):
    table = soup.find('table', id='ctl00_ContentPlaceHolder1_GV_Team')
    if not table:
        table = soup.find('table', id='ctl00_ContentPlaceHolder1_GridView1')
    if not table:
        table = soup.find('table', id='ctl00_ContentPlaceHolder1_GridView2')
    if not table:
        return pd.DataFrame()
        
    df = pd.read_html(StringIO(str(table)), header=0)[0]
    
    # Map to target schema
    # Columns expected: [級別, 項目, 記錄, 姓名, 單位名稱, 日期, 賽事]
    # Current table usually has: [項目, 記錄, 保持者, 單位名稱, 日期, 活動名稱]
    
    # Add empty columns if not exist
    for col in ["項目", "記錄", "保持者", "單位名稱", "日期", "活動名稱"]:
        if col not in df.columns:
            df[col] = ""
            
    out_df = pd.DataFrame()
    out_df["級別"] = [level_name] * len(df)
    out_df["項目"] = df["項目"].astype(str).str.replace(r"^.*游泳\s*", "", regex=True)
    out_df["記錄"] = df["記錄"].astype(str)
    out_df["姓名"] = df["保持者"].astype(str)
    out_df["單位名稱"] = df["單位名稱"].astype(str)
    out_df["日期"] = df["日期"].astype(str)
    out_df["賽事"] = df["活動名稱"].astype(str)
    
    return out_df

def ctsa_soup_parse_team_inquiry_form(soup, tag_form_name="aspnetForm"):
    """Collect hidden ASP.NET form values and available select options."""
    form = soup.find("form", id=tag_form_name)
    if not form:
        form = soup.find("form")
        
    form_data = {}
    options_map = {} # dict of name -> dict of text -> value
    
    if form:
        for inp in form.find_all("input"):
            if inp.get("name"):
                form_data[inp.get("name")] = inp.get("value") or ''
                
        for sel in form.find_all("select"):
            name = sel.get("name")
            if name:
                opt_map = {}
                for opt in sel.find_all("option"):
                    val = opt.get("value") or ''
                    text = opt.text.strip()
                    opt_map[text] = val
                    
                options_map[name] = opt_map
                
                # set default value
                selected = sel.find("option", selected=True)
                if selected:
                    form_data[name] = selected.get("value") or ''
                else:
                    first = sel.find("option")
                    form_data[name] = first.get("value") or '' if first else ''
                    
    return form_data, options_map

def _strip_gridview_pager_rows(table) -> BeautifulSoup:
    """Return a copy of ``table`` with ASP.NET GridView pager rows removed.

    Working on a copy preserves pager links in the caller's original soup so
    pagination loops can still inspect ``__doPostBack(..., 'Page$N')``.
    """
    table_copy = BeautifulSoup(str(table), "lxml")
    target = table_copy.find("table") or table_copy

    for tr in list(target.find_all("tr")):
        if tr.attrs is None or tr.find_parent("table") is not target:
            continue
        classes = tr.get("class") or []
        if "cssPager" in classes:
            tr.decompose()
            continue
        # Handle <tbody>-wrapped ASP.NET pagers without cssPager class
        if tr.find("table") is not None:
            has_page_link = any(
                "Page$" in (a.get("href") or "")
                for a in tr.find_all("a", href=True)
            )
            if has_page_link:
                tr.decompose()

    return target


def ctsa_soup_parse_team_inquiry_table(soup):
    table = soup.find('table', id='ctl00_ContentPlaceHolder1_GV_Race')
    if not table:
        table = soup.find('table', id='ctl00_ContentPlaceHolder1_GridView1')
    if not table:
        return pd.DataFrame()

    clean_table = _strip_gridview_pager_rows(table)
    rows = clean_table.find_all("tr")
    if len(rows) <= 1:
        return pd.DataFrame()

    df = pd.read_html(StringIO(str(clean_table)), header=0)[0]

    # Drop any residual numeric-only pager row if present
    if not df.empty and "序號" in df.columns:
        df = df[df["序號"].astype(str).str.strip().ne("")].copy()

    # Map to standard column names while preserving raw fields
    if "單位" in df.columns and "單位名稱" not in df.columns:
        df = df.rename(columns={"單位": "單位名稱"})
    if "參賽者" in df.columns and "姓名" not in df.columns:
        df["姓名"] = df["參賽者"]

    if "項目名稱" in df.columns:
        df[["歲級", "項目"]] = df["項目名稱"].astype(str).str.extract(r"^(.*?)游泳\s*(.*)$")

    return df.reset_index(drop=True)
