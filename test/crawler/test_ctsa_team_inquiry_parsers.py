import pytest
import pandas as pd
from bs4 import BeautifulSoup
from io import StringIO

from octopus_cli.crawler.ctsa import (
    ctsa_soup_parse_team_inquiry_form,
    ctsa_soup_parse_team_inquiry_table,
)

MOCK_FORM_HTML = """
<html>
  <body>
    <form id="aspnetForm" action="./default.aspx?Activity_ID=169">
      <input type="hidden" name="__VIEWSTATE" value="abc" />
      <input type="hidden" name="__EVENTVALIDATION" value="def" />
      <select name="ctl00$ContentPlaceHolder1$DD_Parent_Unit_Name">
        <option value="" selected="selected">請選擇</option>
        <option value="114">範例國小</option>
        <option value="115">範例151中學</option>
      </select>
      <input type="submit" name="ctl00$ContentPlaceHolder1$Btn_Search" value="查 詢" />
      <input type="submit" name="ctl00$ContentPlaceHolder1$Btn_Clear" value="清 除" />
    </form>
  </body>
</html>
"""

MOCK_TABLE_HTML = """
<html>
  <body>
    <table id="ctl00_ContentPlaceHolder1_GridView1">
      <tr>
        <th>序號</th><th>賽程編號</th><th>時間</th><th>項目名稱</th><th>賽別</th><th>單位</th><th>參賽者</th><th>成績</th><th>分段成績(僅供參考)</th><th>名次</th><th>狀態</th><th>組次</th><th>水道</th><th>備註</th>
      </tr>
      <tr>
        <td>1</td><td>1</td><td>2026/01/26</td><td>11 & 12歲級男子組游泳 400公尺混合式</td><td>決賽</td><td>範例國小</td><td>王大明</td><td>06:27.72</td><td>-</td><td>7.0</td><td>正常</td><td>1</td><td>3</td><td>-</td>
      </tr>
      <tr class="cssPager">
        <td><table><tr><td><span>1</span></td><td><a href="javascript:__doPostBack('ctl00$ContentPlaceHolder1$GridView1','Page$2')">2</a></td></tr></table></td>
      </tr>
    </table>
  </body>
</html>
"""

def test_parse_team_inquiry_form():
    soup = BeautifulSoup(MOCK_FORM_HTML, "lxml")
    form_data, options_map = ctsa_soup_parse_team_inquiry_form(soup)
    
    # Assert hidden fields are extracted
    assert form_data.get("__VIEWSTATE") == "abc"
    assert form_data.get("__EVENTVALIDATION") == "def"
    
    # Assert button fields are present if type input, actually we parse all inputs
    assert form_data.get("ctl00$ContentPlaceHolder1$Btn_Search") == "查 詢"
    
    # Assert select mapping
    team_dropdown = "ctl00$ContentPlaceHolder1$DD_Parent_Unit_Name"
    assert team_dropdown in options_map
    assert options_map[team_dropdown]["範例國小"] == "114"
    assert options_map[team_dropdown]["範例151中學"] == "115"
    
def test_parse_team_inquiry_table():
    soup = BeautifulSoup(MOCK_TABLE_HTML, "lxml")
    df = ctsa_soup_parse_team_inquiry_table(soup)
    
    # Should be pd dataframe with 1 row (pagination row removed)
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 1
    
    # Evaluate column maps
    assert "單位名稱" in df.columns
    assert df.iloc[0]["單位名稱"] == "範例國小"
    assert df.iloc[0]["成績"] == "06:27.72"
    
    # Evaluate RegEx extraction of 項目名稱
    assert "歲級" in df.columns
    assert "項目" in df.columns
    assert df.iloc[0]["歲級"] == "11 & 12歲級男子組"
    assert df.iloc[0]["項目"] == "400公尺混合式"


def test_parse_team_inquiry_tbody_pager_without_css_class_and_preserves_soup():
    html = """
    <html>
      <body>
        <table id="ctl00_ContentPlaceHolder1_GridView1">
          <tbody>
            <tr>
              <th>序號</th><th>賽程編號</th><th>時間</th><th>項目名稱</th><th>賽別</th><th>單位</th><th>參賽者</th><th>成績</th><th>分段成績(僅供參考)</th><th>名次</th><th>狀態</th><th>組次</th><th>水道</th><th>備註</th>
            </tr>
            <tr>
              <td>1</td><td>2</td><td>2026/11/14</td><td>11 & 12歲級女子組游泳 50公尺自由式</td><td>預賽</td><td>範例國小</td><td>王範例</td><td>00:31.50</td><td>-</td><td>1</td><td>正常</td><td>1</td><td>4</td><td></td>
            </tr>
            <tr>
              <td colspan="14">
                <table><tbody><tr><td><span>1</span></td><td><a href="javascript:__doPostBack('ctl00$ContentPlaceHolder1$GridView1','Page$2')">2</a></td></tr></tbody></table>
              </td>
            </tr>
          </tbody>
        </table>
      </body>
    </html>
    """
    soup = BeautifulSoup(html, "lxml")
    df = ctsa_soup_parse_team_inquiry_table(soup)

    assert len(df) == 1
    assert df.iloc[0]["姓名"] == "王範例"
    # Original soup must keep pager link so pagination loop can advance
    assert any("Page$2" in (a.get("href") or "") for a in soup.find_all("a", href=True))


def test_ctsa_team_results_to_standard_schema():
    from octopus_cli.crawler.ctsa_api import ctsa_team_results_to_standard_schema
    from octopus_cli.tool.schema import STANDARD_RESULT_COLUMNS

    soup = BeautifulSoup(MOCK_TABLE_HTML, "lxml")
    raw_df = ctsa_soup_parse_team_inquiry_table(soup)
    std_df = ctsa_team_results_to_standard_schema(raw_df, meet_name="115範例賽")

    assert list(std_df.columns) == STANDARD_RESULT_COLUMNS
    assert len(std_df) == 1
    assert std_df.iloc[0]["比賽成績"] == "00:06:27.72"
    assert std_df.iloc[0]["賽制"] == "決賽"
    assert std_df.iloc[0]["賽事"] == "115範例賽"
