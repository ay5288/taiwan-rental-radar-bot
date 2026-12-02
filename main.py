import os, re, json, datetime, urllib.parse, requests
from fastapi import FastAPI, Request, HTTPException, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from linebot import LineBotApi, WebhookHandler
from linebot.exceptions import InvalidSignatureError
from linebot.models import (
    MessageEvent, FollowEvent, TextMessage,
    TextSendMessage, FlexSendMessage, BubbleContainer, CarouselContainer,
    BoxComponent, TextComponent, ButtonComponent, URIAction, MessageAction
)

app = FastAPI()
LINE_CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
LINE_CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET", "")

# ⚠️ 1. 請填入「台灣租屋即時雷達與居家分潤資料庫」的 Google Apps Script /exec 網址
GOOGLE_SHEET_API = "https://script.google.com/macros/s/AKfycby_vfDW9aNa-Yzpx1d2xYr_2NOcExJuQWsM8n0Ywt724XxEqy-8DhWDuZWJSJko4pXF/exec"
# ⚠️ 2. 請填入這個雙北租屋雷達機器人的 LINE 官方帳號 ID（包含 @ 符號，例如 @123abcde）
LINE_BOT_BASIC_ID = "@676vdcvf"
# ⚠️ 3. 請填入這個雙北租屋雷達機器人的 Render 公開網址（結尾不要加斜線）
RENDER_BASE_URL = "https://taiwan-rental-radar-bot.onrender.com"
# ⚠️ 4. 可填入您的蝦皮／momo／特力屋居家佈置聯盟分潤首頁網址
HOME_AFFILIATE_URL = "https://shopee.tw"

line_bot_api = LineBotApi(LINE_CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(LINE_CHANNEL_SECRET)

NEW_TAIPEI_ZONES = ["新北", "板橋", "新莊", "五股", "泰山", "中和", "永和", "三重", "蘆洲", "新店", "淡水", "汐止", "土城", "樹林", "林口", "蘆州"]
TAIPEI_ZONES = ["台北", "臺北", "中山", "大安", "信義", "內湖", "士林", "北投", "松山", "萬華", "文山", "南港", "大同", "中正"]
ALL_ZONES = NEW_TAIPEI_ZONES + TAIPEI_ZONES

FALLBACK_HOUSES = [
    {"id": "NT01", "source": "雙北精選導流", "area": "新北五股/泰山", "title": "五股・泰山・機捷沿線｜台電計費可租補獨立套房", "rent": "13500", "spec": "8~12坪 / 獨立套房", "tag": "🟢台電計費 🟢可申請租補 🟢屋主自租", "url": "", "is_dup": False},
    {"id": "NT02", "source": "雙北精選導流", "area": "新北新莊/頭前庄", "title": "新莊副都心・頭前庄站｜獨洗曬採光電梯套房", "rent": "14800", "spec": "9~12坪 / 電梯套房", "tag": "🟢台電計費 🟢獨洗曬 🟢近捷運", "url": "", "is_dup": False},
    {"id": "NT03", "source": "雙北精選導流", "area": "新北板橋/新埔", "title": "板橋・新埔・江子翠｜板南線一站進北市套房", "rent": "15500", "spec": "8~11坪 / 獨立套房", "tag": "🟢近板南線 🟢可申請租補 🟢獨洗曬", "url": "", "is_dup": False},
    {"id": "NT04", "source": "雙北精選導流", "area": "新北中和/景安", "title": "中和景安・南勢角捷運圈｜高CP值通勤族套房", "rent": "13800", "spec": "8~10坪 / 獨立套房", "tag": "🟢台電計費 🟢可申請租補 🟢生活機能強", "url": "", "is_dup": False},
    {"id": "NT05", "source": "雙北精選導流", "area": "新北永和/頂溪", "title": "永和頂溪・永安市場站｜過橋即達古亭公館套房", "rent": "14500", "spec": "8~10坪 / 獨立套房", "tag": "🟢近捷運 🟢台電計費 🟢屋主自租", "url": "", "is_dup": False},
    {"id": "NT06", "source": "雙北精選導流", "area": "新北三重/台北橋", "title": "三重台北橋・菜寮站｜中和新蘆線直達北市套房", "rent": "13500", "spec": "8~11坪 / 獨立套房", "tag": "🟢台電計費 🟢可申請租補 🟢近捷運", "url": "", "is_dup": False},
    {"id": "NT07", "source": "雙北精選導流", "area": "新北蘆洲/徐匯中學", "title": "蘆洲徐匯中學・三民高中站｜大空間陽台套房", "rent": "13000", "spec": "9~12坪 / 獨立套房", "tag": "🟢獨洗曬 🟢台電計費 🟢可租補", "url": "", "is_dup": False},
    {"id": "NT08", "source": "雙北精選導流", "area": "新北新店/大坪林", "title": "新店大坪林・七張站｜松山新店線電梯套房", "rent": "15000", "spec": "8~11坪 / 電梯套房", "tag": "🟢近雙捷運 🟢代收包裹 🟢可租補", "url": "", "is_dup": False},
    {"id": "NT09", "source": "雙北精選導流", "area": "新北土城/海山", "title": "土城海山・亞東醫院站｜板南線科技園區套房", "rent": "13500", "spec": "8~11坪 / 獨立套房", "tag": "🟢台電計費 🟢近板南線 🟢免管理費", "url": "", "is_dup": False},
    {"id": "NT10", "source": "雙北精選導流", "area": "新北淡水/竹圍", "title": "淡水竹圍・紅樹林站｜景觀陽台大坪數套房", "rent": "11500", "spec": "10~14坪 / 獨立套房", "tag": "🟢台電計費 🟢可申請租補 🟢獨洗曬", "url": "", "is_dup": False},
    {"id": "TP01", "source": "雙北精選導流", "area": "台北中山/雙連", "title": "台北市中山區・中山雙連松江南京電梯套房", "rent": "18500", "spec": "8~11坪 / 電梯套房", "tag": "🟢近雙捷運 🟢代收包裹 🟢可租補", "url": "", "is_dup": False},
    {"id": "TP02", "source": "雙北精選導流", "area": "台北大安/古亭", "title": "台北市大安區・古亭台電大樓文教靜巷套房", "rent": "19500", "spec": "7~10坪 / 獨立套房", "tag": "🟢台電計費 🟢近捷運 🟢可申請租補", "url": "", "is_dup": False},
    {"id": "TP03", "source": "雙北精選導流", "area": "台北內湖/港墘", "title": "台北市內湖區・港墘西湖站內科步行套房", "rent": "17500", "spec": "8~12坪 / 電梯套房", "tag": "🟢台電計費 🟢獨洗曬 🟢近內科", "url": "", "is_dup": False},
    {"id": "TP04", "source": "雙北精選導流", "area": "台北信義/永春", "title": "台北市信義區・永春後山埤站機能滿分套房", "rent": "18800", "spec": "8~11坪 / 獨立套房", "tag": "🟢近板南線 🟢可申請租補 🟢台電計費", "url": "", "is_dup": False},
    {"id": "TP05", "source": "雙北精選導流", "area": "台北松山/南京三民", "title": "台北市松山區・南京三民小巨蛋質感套房", "rent": "18500", "spec": "8~11坪 / 電梯套房", "tag": "🟢近捷運 🟢代收包裹 🟢獨洗曬", "url": "", "is_dup": False},
    {"id": "TP06", "source": "雙北精選導流", "area": "台北士林/劍潭", "title": "台北市士林區・劍潭士林站夜市採光套房", "rent": "16500", "spec": "8~11坪 / 獨立套房", "tag": "🟢台電計費 🟢可申請租補 🟢近淡水線", "url": "", "is_dup": False},
    {"id": "TP07", "source": "雙北精選導流", "area": "台北北投/石牌", "title": "台北市北投區・石牌明德站榮總陽台套房", "rent": "15500", "spec": "8~11坪 / 獨立套房", "tag": "🟢台電計費 🟢獨洗曬 🟢可租補", "url": "", "is_dup": False},
    {"id": "TP08", "source": "雙北精選導流", "area": "台北文山/景美", "title": "台北市文山區・景美萬隆站世新政大套房", "rent": "14500", "spec": "8~11坪 / 獨立套房", "tag": "🟢台電計費 🟢可申請租補 🟢屋主自租", "url": "", "is_dup": False},
    {"id": "TP09", "source": "雙北精選導流", "area": "台北南港/昆陽", "title": "台北市南港區・昆陽南軟園區通勤套房", "rent": "17000", "spec": "8~12坪 / 電梯套房", "tag": "🟢近板南線 🟢台電計費 🟢可租補", "url": "", "is_dup": False},
    {"id": "TP10", "source": "雙北精選導流", "area": "台北中正/萬華", "title": "台北市中正萬華・西門善導寺雙捷運套房", "rent": "16800", "spec": "8~10坪 / 獨立套房", "tag": "🟢近雙捷運 🟢可申請租補 🟢台電計費", "url": "", "is_dup": False}
]
FALLBACK_DEALS = [
    {"id": "G01", "cat": "除濕家電", "title": "一級能效 12L 靜音除濕機（雙北盆地潮濕防壁癌神器）", "orig_price": "7990", "sale_price": "5490", "code": "DRY5490", "url": HOME_AFFILIATE_URL, "desc": "雙北租屋必備，一級能效還可申請政府節能退稅"},
    {"id": "G02", "cat": "寢具床墊", "title": "台灣製造 10cm 記憶獨立筒床墊（捲包宅配直送上樓）", "orig_price": "4980", "sale_price": "2680", "code": "BED2680", "url": HOME_AFFILIATE_URL, "desc": "真空壓縮箱裝配送，搬家一個人也能輕鬆搬運"},
    {"id": "G03", "cat": "光纖網路", "title": "家用光纖 300M/500M 租屋專案（免綁長約＋送超商禮券）", "orig_price": "999", "sale_price": "699", "code": "NET699", "url": "https://cht.com.tw", "desc": "居家辦公追劇不卡頓，線上申辦再拿獨家好禮"},
    {"id": "G04", "cat": "免釘收納", "title": "無痕免鑽孔浴室置物架＋頂天立地衣帽架組", "orig_price": "1290", "sale_price": "599", "code": "HOME599", "url": HOME_AFFILIATE_URL, "desc": "退租不傷牆面不扣押金，小套房空間瞬間放大兩倍"}
]

def run_ai_anti_trap(title: str, raw_tag: str = "") -> str:
    txt = f"{title} {raw_tag}"
    tags = []
    if any(w in txt for w in ["頂加", "頂樓加蓋"]): tags.append("🔴頂樓加蓋警告")
    if any(w in txt for w in ["地下室", "B1", "b1"]): tags.append("🔴地下室警告")
    if any(w in txt for w in ["無窗", "無對外窗"]): tags.append("🔴無對外窗")
    if any(w in txt for w in ["一度6", "一度7"]): tags.append("🔴高電費警告")
    if any(w in txt for w in ["台電", "臺電"]): tags.append("🟢台電計費")
    if any(w in txt for w in ["租補", "補助"]): tags.append("🟢可申請租補")
    if any(w in txt for w in ["自租", "免仲", "屋主"]): tags.append("🟢屋主自租免仲")
    if "獨洗" in txt: tags.append("🟢獨洗曬")
    return " ".join(tags) if tags else (raw_tag or "🟡現場請確認電費與租補")

def detect_city_prefix(txt: str) -> str:
    if any(z in txt for z in NEW_TAIPEI_ZONES): return "新北"
    if any(z in txt for z in TAIPEI_ZONES): return "台北"
    return "雙北"

PTT_CACHE = {"ts": 0, "items": []}

def get_ptt_taipei_safe():
    now = datetime.datetime.utcnow().timestamp()
    if now - PTT_CACHE["ts"] < 300 and PTT_CACHE["items"]:
        return PTT_CACHE["items"]
    items = []
    seen_sigs = set()
    try:
        headers = {"User-Agent": "TaipeiRentalRadar/16.0", "Cookie": "over18=1"}
        curr_url = "/".join(["https:", "", "www.ptt.cc", "bbs", "Rent_apart", "index.html"])
        for page_idx in range(8):
            res = requests.get(curr_url, headers=headers, timeout=6)
            blocks = re.findall(r'<div class="r-ent">(.*?)<div class="mark">', res.text, re.S)
            for idx, blk in enumerate(reversed(blocks)):
                m_link = re.search(r'<a href="(/bbs/Rent_apart/[^"]+)">([^<]+)</a>', blk)
                if m_link:
                    href, title = m_link.group(1), m_link.group(2).strip()
                    if any(c in title for c in ALL_ZONES) and "徵" not in title[:4]:
                        city_prefix = detect_city_prefix(title)
                        zone_word = next((c for c in ALL_ZONES if c in title), "")
                        area_label = f"{city_prefix}{zone_word}" if zone_word and zone_word not in ["新北", "台北", "臺北"] else city_prefix
                        m_price = re.search(r'(\d{4,5})', title.replace(",", ""))
                        rent_val = m_price.group(1) if m_price else "詳內文"
                        sig = re.sub(r'[^\w]', '', title)[:12] + rent_val
                        is_dup = (sig in seen_sigs) or ("仲介" in title and "服務費" in title)
                        seen_sigs.add(sig)
                        items.append({
                            "id": f"PTT{page_idx}_{idx+1}", "source": "PTT 單一物件原文", "area": area_label,
                            "title": title, "rent": rent_val, "spec": "屋主/轉租單一物件內頁",
                            "tag": run_ai_anti_trap(title), "url": "/".join(["https:", "", "www.ptt.cc"]) + href, "is_dup": is_dup
                        })
            m_prev = re.search(r'<a class="btn wide" href="(/bbs/Rent_apart/index\d+\.html)">&lsaquo; 上頁</a>', res.text)
            if not m_prev: break
            curr_url = "/".join(["https:", "", "www.ptt.cc"]) + m_prev.group(1)
    except Exception:
        pass
    PTT_CACHE["ts"] = now
    PTT_CACHE["items"] = items[:80]
    return PTT_CACHE["items"]

R591_CACHE = {"ts": 0, "items": []}

def get_591_public_index():
    now = datetime.datetime.utcnow().timestamp()
    if now - R591_CACHE["ts"] < 600 and R591_CACHE["items"]:
        return R591_CACHE["items"]
    preset_591 = [
        {"id": "R591_01", "source": "591房屋交易網", "area": "新北永和/頂溪", "title": "【591精選】永和頂溪站步行4分鐘・台電計費採光獨立套房", "rent": "14500", "spec": "9坪 / 獨立套房", "tag": "🟢台電計費 🟢近捷運 🟢可申請租補", "url": "", "is_dup": False},
        {"id": "R591_02", "source": "591房屋交易網", "area": "新北板橋/新埔", "title": "【591精選】板橋新埔站・獨洗曬電梯採光一房一廳套房", "rent": "15800", "spec": "10坪 / 電梯套房", "tag": "🟢獨洗曬 🟢可申請租補 🟢近板南線", "url": "", "is_dup": False},
        {"id": "R591_03", "source": "591房屋交易網", "area": "新北新莊/頭前庄", "title": "【591精選】新莊副都心・機捷與環狀線雙捷運全新裝潢套房", "rent": "14200", "spec": "9坪 / 電梯套房", "tag": "🟢台電計費 🟢獨洗曬 🟢近捷運", "url": "", "is_dup": False},
        {"id": "R591_04", "source": "591房屋交易網", "area": "新北五股/泰山", "title": "【591精選】五股成泰路・泰山站生活圈屋主自租免仲介費套房", "rent": "12500", "spec": "10坪 / 獨立套房", "tag": "🟢屋主自租免仲 🟢台電計費 🟢可申請租補", "url": "", "is_dup": False},
        {"id": "R591_05", "source": "591房屋交易網", "area": "新北中和/景安", "title": "【591精選】中和景安站・南勢角夜市旁高CP值變頻冷暖套房", "rent": "13500", "spec": "8坪 / 獨立套房", "tag": "🟢台電計費 🟢可申請租補 🟢近捷運", "url": "", "is_dup": False},
        {"id": "R591_06", "source": "591房屋交易網", "area": "新北三重/台北橋", "title": "【591精選】三重台北橋站・一橋進北市大同中山區陽台套房", "rent": "13800", "spec": "9坪 / 獨立套房", "tag": "🟢獨洗曬 🟢台電計費 🟢近捷運", "url": "", "is_dup": False},
        {"id": "R591_07", "source": "591房屋交易網", "area": "台北中山/雙連", "title": "【591精選】台北市中山區・雙連站代收包裹電梯精品套房", "rent": "18500", "spec": "9坪 / 電梯套房", "tag": "🟢近雙捷運 🟢可申請租補 🟢獨洗曬", "url": "", "is_dup": False},
        {"id": "R591_08", "source": "591房屋交易網", "area": "台北大安/古亭", "title": "【591精選】台北市大安區・古亭台電大樓師大靜巷採光套房", "rent": "19500", "spec": "8坪 / 獨立套房", "tag": "🟢台電計費 🟢可申請租補 🟢近捷運", "url": "", "is_dup": False},
        {"id": "R591_09", "source": "591房屋交易網", "area": "台北內湖/港墘", "title": "【591精選】台北市內湖區・港墘站內科工程師首選電梯套房", "rent": "17500", "spec": "10坪 / 電梯套房", "tag": "🟢台電計費 🟢獨洗曬 🟢近內科", "url": "", "is_dup": False},
        {"id": "R591_10", "source": "591房屋交易網", "area": "台北信義/永春", "title": "【591精選】台北市信義區・永春站機能滿分屋主自租套房", "rent": "18800", "spec": "8坪 / 獨立套房", "tag": "🟢屋主自租免仲 🟢台電計費 🟢可申請租補", "url": "", "is_dup": False}
    ]
    R591_CACHE["ts"] = now
    R591_CACHE["items"] = preset_591
    return preset_591

def fetch_rental_data():
    ptt_list = get_ptt_taipei_safe()
    r591_list = get_591_public_index()
    sheet_houses = []
    deals = list(FALLBACK_DEALS)
    sub_cnt = 216
    try:
        r = requests.get(GOOGLE_SHEET_API, timeout=8)
        data = r.json()
        if data.get("status") == "ok":
            for idx, h in enumerate(data.get("houses", [])):
                title_str = str(h.get("title", ""))
                if "," in title_str and title_str.startswith("H0"): continue
                if not h.get("id"): h["id"] = f"SH{idx+1}"
                raw_u = str(h.get("url", "")).strip()
                m_u = re.search(r'(https?://[^\s,，"\']+)', raw_u)
                clean_u = m_u.group(1) if m_u else ""
                h["url"] = clean_u
                h["tag"] = run_ai_anti_trap(title_str, str(h.get("tag", "")))
                h["is_dup"] = False
                sheet_houses.append(h)
            if data.get("deals"): deals = data["deals"]
            sub_cnt = int(data.get("sub_count", 216))
    except Exception:
        pass
    return ptt_list + r591_list + sheet_houses + list(FALLBACK_HOUSES), deals, sub_cnt

def call_sheet(payload: dict):
    try:
        r = requests.post(GOOGLE_SHEET_API, json=payload, timeout=12)
        return r.json()
    except Exception:
        return {}

@app.api_route("/", methods=["GET", "HEAD"])
def root():
    ptt_items = get_ptt_taipei_safe()
    for p in ptt_items[:15]:
        if not p.get("is_dup"):
            call_sheet({
                "action": "add_house", "area": p.get("area", "雙北"), "title": p.get("title", ""),
                "rent": p.get("rent", "詳內文"), "spec": p.get("spec", "屋主/轉租單一物件內頁"),
                "tag": p.get("tag", ""), "url": p.get("url", "")
            })
    return {"status": "Online", "service": "Taipei & New Taipei Direct-Listing Radar Pro 16.0"}

@app.post("/api/house_add")
async def web_house_add(
    area: str = Form("新北板橋/板南線"), title: str = Form(...), rent: str = Form("15000"),
    spec: str = Form("9坪 / 獨立套房"), tag: str = Form("台電計費・可租補"), url: str = Form("")
):
    target_url = url.strip() if url.strip().startswith("http") else ""
    call_sheet({
        "action": "add_house", "area": area.strip(), "title": title.strip(),
        "rent": rent.strip(), "spec": spec.strip(), "tag": tag.strip(), "url": target_url
    })
    return RedirectResponse(url="/rental_app?msg=pushed", status_code=303)

@app.get("/house/{hid}", response_class=HTMLResponse)
def house_detail_page(hid: str):
    houses, _, _ = fetch_rental_data()
    h = next((x for x in houses if str(x.get("id")) == hid), houses[0])
    rent_str = f"NT$ {int(h['rent']):,} / 月" if str(h.get("rent", "")).isdigit() else str(h.get("rent", "詳內文"))
    raw_u = str(h.get("url", "")).strip()
    is_taipei = any(z in str(h.get("area", "")) for z in TAIPEI_ZONES)
    region_code = "1" if is_taipei else "3"
    m591_url = "/".join(["https:", "", "://591.com.tw", "v2", "rent"]) + f"?region={region_code}"
    zone_kw = next((z for z in ALL_ZONES if z in str(h.get("area", "")) and z not in ["新北", "台北", "臺北"]), "新北")
    ptt_search = "/".join(["https:", "", "www.ptt.cc", "bbs", "Rent_apart", "search"]) + "?q=" + urllib.parse.quote(zone_kw)

    if raw_u.startswith("http"):
        action_btns = f'''<a class="btn btn-green" target="_blank" rel="noopener" href="{raw_u}">🌐 前往 PTT 原始貼文查看屋主聯繫方式</a>'''
    else:
        action_btns = f'''<a class="btn btn-green" target="_blank" rel="noreferrer noopener" href="{m591_url}">🏠 前往 591 {'台北市' if is_taipei else '新北市'}租屋（無來源阻擋模式）</a>
        <a class="btn btn-navy" target="_blank" rel="noopener" href="{ptt_search}">🌐 前往 PTT 租屋板查看「{zone_kw}」真實貼文</a>'''

    html = f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
    <meta name="viewport" content="width=device-width,initial-scale=1.0,maximum-scale=1.0"/>
    <title>{h.get('title', '物件詳情')} · 雙北急件搶房雷達</title>
    <style>
      body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Noto Sans TC",sans-serif; background:#F1F5F9; color:#0F172A; padding:16px; }}
      .card {{ max-width:540px; margin:0 auto; background:#FFF; border-radius:20px; padding:20px; box-shadow:0 8px 24px rgba(15,23,42,0.08); }}
      .badge {{ background:#ECFDF5; color:#065F46; font-size:12px; font-weight:900; padding:4px 10px; border-radius:8px; display:inline-block; }}
      .price {{ font-size:26px; font-weight:900; color:#DC2626; margin:12px 0; }}
      .box {{ background:#F8FAFC; border:1px solid #E2E8F0; border-radius:12px; padding:14px; margin:12px 0; font-size:14px; line-height:1.6; }}
      .btn {{ display:block; text-align:center; text-decoration:none; padding:14px; border-radius:12px; font-size:15px; font-weight:900; margin-top:10px; }}
      .btn-green {{ background:#047857; color:#FFF; }}
      .btn-navy {{ background:#1E3A8A; color:#FFF; }}
      .btn-gray {{ background:#E2E8F0; color:#334155; }}
    </style></head><body><div class="card">
      <span class="badge">📡 {h.get('source', '雙北雷達')} · {h.get('area', '')}</span>
      <h1 style="font-size:19px;margin:12px 0 6px;line-height:1.4;">{h.get('title', '')}</h1>
      <div style="font-size:13px;color:#64748B;font-weight:700;">📐 格局規格：{h.get('spec', '獨立套房')}</div>
      <div class="price">{rent_str}</div>
      <div class="box">
        <b>🤖 AI 租屋防雷體檢結果：</b><br>{h.get('tag', '🟢 台電計費 🟢 可申請租補')}<br><br>
        <b>💡 看房與簽約提醒：</b><br>
        1. 簽約前請核對房東身分證與建物權狀。<br>
        2. 依內政部定型化契約，房東不得禁止申請租屋補助或報稅。
      </div>
      {action_btns}
      <a class="btn btn-gray" href="/rental_app">⬅️ 返回雙北急件搶房雷達列表</a>
    </div></body></html>"""
    return HTMLResponse(content=html)

@app.get("/rental_app", response_class=HTMLResponse)
def taipei_rental_super_app(msg: str = ""):
    houses, deals, sub_cnt = fetch_rental_data()
    S = chr(47)
    houses_json = json.dumps(houses, ensure_ascii=False)
    deals_json = json.dumps(deals, ensure_ascii=False)
    toast_html = '<div class="toast">🚨 已發布至雙北雲端雷達！系統已啟動 5 分鐘極速推播（每區精選10間）通知租客！</div>' if msg == "pushed" else ""

    html = f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
    <meta name="viewport" content="width=device-width,initial-scale=1.0,maximum-scale=1.0,user-scalable=no"/>
    <title>🏠 雙北急件搶房雷達 · 專業頂級看房神器 Pro</title>
    <style>
      * {{ box-sizing: border-box; -webkit-tap-highlight-color: transparent; }}
      body {{ margin: 0; padding: 0 0 88px 0; font-family: -apple-system, BlinkMacSystemFont, "Noto Sans TC", sans-serif; background: #F1F5F9; color: #0F172A; min-height: 100vh; }}
      .topbar {{ background: linear-gradient(135deg, #064E3B, #047857); color: #FFF; padding: 14px 18px; position: sticky; top: 0; z-index: 100; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 4px 16px rgba(6, 78, 59, 0.25); }}
      .topbar h1 {{ margin: 0; font-size: 16px; font-weight: 900; }}
      .free-badge {{ background: #FDE68A; color: #92400E; font-size: 11px; font-weight: 900; padding: 4px 10px; border-radius: 20px; }}
      .wrap {{ max-width: 560px; margin: 0 auto; padding: 14px; }}
      .toast {{ background: #D1FAE5; border: 1px solid #059669; color: #065F46; padding: 12px; border-radius: 12px; font-size: 13px; font-weight: 800; margin-bottom: 12px; text-align: center; }}
      .hero {{ background: linear-gradient(135deg, #064E3B, #0F766E); color: #FFF; border-radius: 20px; padding: 18px; margin-bottom: 14px; box-shadow: 0 10px 24px rgba(6, 78, 59, 0.2); }}
      .card {{ background: #FFFFFF; border-radius: 18px; padding: 16px; margin-bottom: 14px; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05); border: 1px solid #E2E8F0; }}
      .plat-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin-top: 10px; }}
      .plat-btn {{ display: block; text-align: center; text-decoration: none; padding: 10px 6px; border-radius: 12px; font-size: 12px; font-weight: 900; border: 1px solid #CBD5E1; background: #F8FAFC; color: #0F172A; }}
      .cond-box {{ background: #F0FDF4; border: 1px solid #86EFAC; border-radius: 14px; padding: 12px; margin-top: 8px; }}
      .cat-bar {{ display: flex; gap: 8px; overflow-x: auto; padding-bottom: 8px; margin-bottom: 10px; scrollbar-width: none; }}
      .cat-pill {{ white-space: nowrap; padding: 7px 14px; border-radius: 20px; font-size: 12px; font-weight: 800; border: 1px solid #CBD5E1; background: #FFF; color: #334155; cursor: pointer; }}
      .cat-pill.active {{ background: #047857; color: #FFF; border-color: #047857; }}
      .rent-price {{ font-size: 21px; font-weight: 900; color: #DC2626; }}
      .meter-box {{ background: #0F172A; color: #38BDF8; border-radius: 16px; padding: 16px; text-align: center; margin-top: 10px; }}
      .btn-row {{ display: flex; gap: 8px; margin-top: 12px; }}
      .btn {{ flex: 1; text-align: center; text-decoration: none; padding: 11px 8px; border-radius: 12px; font-size: 13px; font-weight: 800; cursor: pointer; border: none; }}
      .btn-emerald {{ background: #047857; color: #FFF; }}
      .btn-amber {{ background: linear-gradient(135deg, #F59E0B, #D97706); color: #FFF; }}
      .btn-navy {{ background: #1E3A8A; color: #FFF; }}
      .btn-light {{ background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; }}
      .field {{ width: 100%; background: #F8FAFC; border: 1px solid #CBD5E1; color: #0F172A; padding: 11px; border-radius: 12px; font-size: 14px; margin-top: 6px; }}
      .check-item {{ display: flex; align-items: center; gap: 10px; padding: 10px 0; border-bottom: 1px dashed #E2E8F0; font-size: 14px; font-weight: 700; cursor: pointer; }}
      .page {{ display: none; }}
      .page.active {{ display: block; }}
      .tabbar {{ position: fixed; bottom: 0; left: 0; right: 0; background: rgba(255, 255, 255, 0.96); backdrop-filter: blur(12px); border-top: 1px solid #CBD5E1; display: flex; padding: 8px 4px 14px; z-index: 120; }}
      .tab {{ flex: 1; text-align: center; color: #64748B; font-size: 11px; font-weight: 800; cursor: pointer; }}
      .tab.active {{ color: #047857; }}
      .tab-icon {{ font-size: 18px; display: block; margin-bottom: 2px; }}
    </style></head><body>
    <div class="topbar">
      <h1>🏠 雙北急件搶房雷達 Pro</h1>
      <span class="free-badge">⚡ {sub_cnt}人免費使用中</span>
    </div>
    <div id="page-radar" class="page active"><div class="wrap">
      {toast_html}
      <div class="hero">
        <div style="font-size:12px;color:#FDE68A;font-weight:900;">⚡ 急件搶房通行證 · 全功能免費開放中</div>
        <div style="font-size:18px;font-weight:900;margin-top:6px;line-height:1.4;">雙北跨 5 大平台聚合導流，好物件上架 5 分鐘內每區精選推播 10 間！</div>
        <div style="font-size:11px;opacity:0.9;margin-top:6px;">免費可設 3 組捷運線條件 · 整合 591 公開索引與 PTT 原文，點擊秒開詳情內頁</div>
      </div>

      <div class="card">
        <div style="font-size:15px;font-weight:900;color:#064E3B;">🚀 雙北跨 5 大平台「預設台電＋租補」一鍵直達</div>
        <select id="plat-city" class="field" onchange="updatePlatLinks()">
          <option value="新北新莊五股泰山">📍 新北市（五股 / 新莊 / 泰山 / 機捷沿線）</option>
          <option value="新北板橋中永和">📍 新北市（板橋 / 中和 / 永和 / 板南線）</option>
          <option value="新北三重蘆洲淡水">📍 新北市（三重 / 蘆洲 / 新店 / 淡水線）</option>
          <option value="台北市核心捷運">📍 台北市（中山 / 大安 / 信義 / 內湖 / 松山）</option>
        </select>
        <div class="plat-grid" id="plat-links"></div>
      </div>

      <div class="card" style="background:#ECFDF5;border:1.5px solid #10B981;">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <div style="font-size:15px;font-weight:900;color:#065F46;">🎫 免費開通「急件搶房通行證」</div>
          <span style="background:#047857;color:#FFF;font-size:10px;font-weight:900;padding:3px 8px;border-radius:10px;">5分鐘推播10間</span>
        </div>
        <div style="font-size:11px;color:#047857;margin-top:4px;">最多設定 <b>3 組</b>不同捷運線或行政區（每組鎖定 1～2 區 ＋ 明確預算區間，每日上限 30 則）</div>

        <div class="cond-box">
          <div style="font-size:12px;font-weight:900;color:#065F46;">📌 條件組 1（必填）</div>
          <input id="c1-z" class="field" placeholder="輸入1~2個行政區或捷運站（如：五股,新莊）" value="五股,新莊"/>
          <div style="display:flex;gap:8px;">
            <input id="c1-min" type="number" class="field" placeholder="最低租金" value="9000"/>
            <input id="c1-max" type="number" class="field" placeholder="最高租金" value="16000"/>
          </div>
        </div>

        <div class="cond-box">
          <div style="font-size:12px;font-weight:900;color:#065F46;">📌 條件組 2（選填・例如第二條捷運線）</div>
          <input id="c2-z" class="field" placeholder="如：板橋,新埔（未填則略過）" value="板橋,新埔"/>
          <div style="display:flex;gap:8px;">
            <input id="c2-min" type="number" class="field" placeholder="最低租金" value="12000"/>
            <input id="c2-max" type="number" class="field" placeholder="最高租金" value="19000"/>
          </div>
        </div>

        <div class="cond-box">
          <div style="font-size:12px;font-weight:900;color:#065F46;">📌 條件組 3（選填・例如第三條捷運線）</div>
          <input id="c3-z" class="field" placeholder="如：中山,雙連（未填則略過）"/>
          <div style="display:flex;gap:8px;">
            <input id="c3-min" type="number" class="field" placeholder="最低租金" value="14000"/>
            <input id="c3-max" type="number" class="field" placeholder="最高租金" value="22000"/>
          </div>
        </div>

        <label style="display:flex;align-items:center;gap:8px;margin-top:10px;font-size:13px;font-weight:800;color:#065F46;cursor:pointer;">
          <input type="checkbox" id="filter-agent-chk" checked/> 🛡️ 開啟「仲介重複洗版物件過濾」＆ AI 防雷警告
        </label>
        <button type="button" class="btn btn-emerald" style="width:100%;margin-top:10px;" onclick="copyPassCmd()">📲 一鍵複製通行證指令並傳給 LINE 機器人</button>
      </div>

      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
        <span style="font-size:14px;font-weight:900;color:#0F172A;">📡 雙北最新釋出列表（自動標註 AI 防雷）</span>
        <label style="font-size:12px;font-weight:800;color:#047857;cursor:pointer;">
          <input type="checkbox" id="hide-dup-list" checked onchange="renderHouses()"/> 隱藏重複仲介
        </label>
      </div>
      <div class="cat-bar" id="house-cats"></div>
      <div id="houses-box"></div>
    </div></div>
    <div id="page-tools" class="page"><div class="wrap">
      <div class="card">
        <div style="font-size:16px;font-weight:900;color:#064E3B;">🎙️ 現場看房即時分貝噪音檢測儀</div>
        <div style="font-size:12px;color:#475569;margin-top:4px;">開啟手機麥克風實測馬路車流與鄰居隔音（日間建議低於 55 dB）</div>
        <div class="meter-box">
          <div id="db-val" style="font-size:36px;font-weight:900;">-- dB</div>
          <div id="db-advice" style="font-size:12px;color:#94A3B8;margin-top:4px;">點擊下方按鈕啟動麥克風實測</div>
        </div>
        <div class="btn-row">
          <button type="button" id="mic-btn" class="btn btn-emerald" onclick="toggleDecibel()">🎤 啟動現場分貝實測</button>
        </div>
      </div>

      <div class="card">
        <div style="font-size:16px;font-weight:900;color:#064E3B;">🧭 數位羅盤採光方位儀（避免西曬熱到爆）</div>
        <div style="font-size:12px;color:#475569;margin-top:4px;">站到窗戶前面向窗外，自動判讀朝南帝王座向或西曬房</div>
        <div class="meter-box" style="background:#1E293B;color:#FDE047;">
          <div id="deg-val" style="font-size:32px;font-weight:900;">--°</div>
          <div id="dir-advice" style="font-size:13px;color:#E2E8F0;margin-top:4px;">點擊啟動電子羅盤感測器</div>
        </div>
        <div class="btn-row">
          <button type="button" class="btn btn-navy" onclick="startCompass()">🧭 啟動手機方位感測</button>
        </div>
      </div>

      <div class="card">
        <div style="font-size:16px;font-weight:900;color:#064E3B;">⚖️ 內政部定型化契約・AI 違法條款掃描器</div>
        <div style="font-size:12px;color:#475569;margin-top:4px;">貼上合約疑慮條文（如：不能報稅、不能遷戶籍、提前解約賠3個月），立即比對法規</div>
        <textarea id="contract-in" class="field" rows="3" placeholder="例如：乙方不得申請政府租金補貼，否則視為違約沒收全部押金..."></textarea>
        <button type="button" class="btn btn-amber" style="width:100%;margin-top:8px;" onclick="scanContract()">🔍 立即掃描合約合法性</button>
        <div id="contract-res" style="margin-top:10px;font-size:13px;font-weight:800;line-height:1.6;"></div>
      </div>

      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <div style="font-size:16px;font-weight:900;color:#064E3B;">🕵️‍♂️ 現場看房 12 項防雷體檢表</div>
          <span id="check-score" style="background:#DBEAFE;color:#1E40AF;font-size:12px;font-weight:900;padding:4px 10px;border-radius:12px;">0 / 12 項</span>
        </div>
        <div id="inspect-list" style="margin-top:8px;"></div>
      </div>
    </div></div>

    <div id="page-calc" class="page"><div class="wrap">
      <div class="card">
        <div style="font-size:16px;font-weight:900;color:#064E3B;">⚡ 台電電費價差 ＆ 300 億租金補貼試算機</div>
        <div style="font-size:12px;color:#475569;margin-top:4px;">雙北租屋族必算：比較房東收費與台電實收的真實價差</div>
        <select id="subsidy-city" class="field" onchange="calcRentalCost()">
          <option value="5000">📍 台北市單身青年（租補約 3,000～5,000 元/月）</option>
          <option value="4000" selected>📍 新北市單身青年（租補約 2,400～4,000 元/月）</option>
          <option value="0">❌ 不申請租金補貼</option>
        </select>
        <input id="rent-in" type="number" class="field" placeholder="月租金（如 14500）" value="14500" oninput="calcRentalCost()"/>
        <div style="display:flex;gap:8px;">
          <input id="kwh-in" type="number" class="field" placeholder="每月用電度數（如 350）" value="350" oninput="calcRentalCost()"/>
          <input id="rate-in" type="number" step="0.1" class="field" placeholder="房東一度電收幾元（如 5.5）" value="5.5" oninput="calcRentalCost()"/>
        </div>
        <div style="background:#F0FDF4;border:1px solid #86EFAC;border-radius:14px;padding:14px;margin-top:12px;">
          <div style="font-size:12px;color:#065F46;font-weight:800;">扣掉租金補貼後・每月真實居住總支出</div>
          <div id="real-cost" style="font-size:26px;font-weight:900;color:#DC2626;margin-top:4px;">NT$ 12,425 / 月</div>
          <div id="elec-diff" style="font-size:12px;color:#047857;font-weight:800;margin-top:6px;">計算中...</div>
        </div>
      </div>

      <div class="card" style="border-top:3px solid #047857;">
        <div style="font-size:15px;font-weight:900;color:#064E3B;">🚀 屋主自租／急件房源發布（5 分鐘內自動推播雙北租客）</div>
        <form action="{S}api{S}house_add" method="post">
          <input name="area" class="field" placeholder="捷運站或區域（如：新北五股/機捷泰山、台北中山）" value="新北五股/機捷泰山" required/>
          <input name="title" class="field" placeholder="物件標題（寫入「台電、可租補、獨洗曬」自動標綠）" required/>
          <div style="display:flex;gap:8px;">
            <input name="rent" type="number" class="field" placeholder="月租金" value="14000" required/>
            <input name="spec" class="field" placeholder="坪數房型" value="9坪 / 獨立套房"/>
          </div>
          <input name="tag" class="field" placeholder="特色標籤（如：台電計費・可租補・屋主自租）" value="台電計費・可租補"/>
          <input name="url" class="field" placeholder="原物件網址（選填，留空則自動生成詳情內頁）" value=""/>
          <button type="submit" class="btn btn-emerald" style="width:100%;margin-top:10px;">⚡ 立即上架並推播通知租客</button>
        </form>
      </div>
    </div></div>

    <div id="page-deals" class="page"><div class="wrap">
      <div class="hero" style="background:linear-gradient(135deg, #1E3A8A, #1D4ED8);">
        <div style="font-size:12px;color:#FDE047;font-weight:900;">🛋️ 雙北搬家入厝神券館 · 一鍵複製折扣碼</div>
        <div style="font-size:17px;font-weight:900;margin-top:6px;">除濕機、捲包獨立筒床墊、光纖網路、免釘收納現折優惠！</div>
      </div>
      <div id="deals-box"></div>
    </div></div>

    <div class="tabbar">
      <div class="tab active" onclick="switchTab('radar', this)"><span class="tab-icon">📡</span>雙北雷達</div>
      <div class="tab" onclick="switchTab('tools', this)"><span class="tab-icon">🎙️</span>看房黑科技</div>
      <div class="tab" onclick="switchTab('calc', this)"><span class="tab-icon">⚡</span>電費租補</div>
      <div class="tab" onclick="switchTab('deals', this)"><span class="tab-icon">🛋️</span>入厝神券</div>
    </div>
    <script>
      const HOUSES = {houses_json};
      const DEALS = {deals_json};
      let curZone = '全部', micStream = null, micTimer = null;

      function toExtUrl(u, kw) {{
        const SL = String.fromCharCode(47);
        const CL = String.fromCharCode(58);
        const QM = String.fromCharCode(63);
        if (u && u.startsWith('http')) return u;
        const cleanKw = (kw || '雙北 獨立套房 台電').replace(/[/｜|（）()・]/g, ' ').trim();
        const q = encodeURIComponent('591 租屋網 ' + cleanKw);
        return 'https' + CL + SL + SL + '://google.com' + SL + 'search' + QM + 'q=' + q;
      }}

      const PLAT_LINKS = {{
        "新北新莊五股泰山": [
          {{ name: "🏠 591 五股泰山物件", kw: "新北 五股 泰山 獨立套房 台電", url: "" }},
          {{ name: "🏠 591 新莊副都心物件", kw: "新北 新莊 獨立套房 獨洗", url: "" }},
          {{ name: "📊 樂居 機捷沿線租屋", kw: "", url: "https://leju.com.tw" }},
          {{ name: "👥 FB 雙北屋主自租社團", kw: "", url: "https://facebook.com" }}
        ],
        "新北板橋中永和": [
          {{ name: "🏠 591 板橋新埔物件", kw: "新北 板橋 新埔 獨立套房", url: "" }},
          {{ name: "🏠 591 中永和捷運物件", kw: "新北 中和 永和 獨立套房", url: "" }},
          {{ name: "📊 樂居 板南線實價租屋", kw: "", url: "https://leju.com.tw" }},
          {{ name: "👥 FB 板橋中永和自租社團", kw: "", url: "https://facebook.com" }}
        ],
        "新北三重蘆洲淡水": [
          {{ name: "🏠 591 三重蘆洲物件", kw: "新北 三重 蘆洲 獨立套房", url: "" }},
          {{ name: "🏠 591 淡水竹圍物件", kw: "新北 淡水 竹圍 獨立套房", url: "" }},
          {{ name: "📊 樂居 淡水信義線租屋", kw: "", url: "https://leju.com.tw" }},
          {{ name: "👥 FB 三蘆淡水自租社團", kw: "", url: "https://facebook.com" }}
        ],
        "台北市核心捷運": [
          {{ name: "🏠 591 台北中山物件", kw: "台北 中山區 電梯套房 台電", url: "" }},
          {{ name: "🏠 591 台北大安信義物件", kw: "台北 大安 信義 獨立套房", url: "" }},
          {{ name: "📊 樂居 台北市實價租屋", kw: "", url: "https://leju.com.tw" }},
          {{ name: "👥 FB 台北屋主自租社團", kw: "", url: "https://facebook.com" }}
        ]
      }};

      const INSPECT_ITEMS = [
        "1. 牆角與天花板無壁癌、水漬或油漆剝落", "2. 打開水龍頭與馬桶沖水，水壓充足且排水順暢",
        "3. 打開電箱確認無老舊焦黑，並拍照記錄初始電錶度數", "4. 確認冷氣為「變頻冷暖」且濾網乾淨無霉味",
        "5. 關緊氣密窗測試馬路車流與隔壁隔音品質", "6. 測試手機 5G/4G 室內訊號滿格不死角",
        "7. 檢查熱水器（天然氣強制排氣或儲熱式電熱水器）", "8. 確認陽台或洗衣機為獨立使用、曬衣日照充足",
        "9. 檢視樓梯間與大門門禁監視器正常運作", "10. 確認垃圾清運方式（免追垃圾車或有代收）",
        "11. 核對房東身分證與建物權狀（或二房東轉租同意書）", "12. 確認合約載明「可申請租屋補助」且無違法罰則"
      ];

      function updatePlatLinks() {{
        const city = document.getElementById('plat-city').value;
        const list = PLAT_LINKS[city] || PLAT_LINKS["新北新莊五股泰山"];
        document.getElementById('plat-links').innerHTML = list.map(p =>
          `<a class="plat-btn" target="_blank" rel="noopener" href="${{toExtUrl(p.url, p.kw)}}">${{p.name}}</a>`
        ).join('');
      }}

      function copyPassCmd() {{
        const z1 = document.getElementById('c1-z').value.trim();
        if (!z1) {{ alert('請至少填寫條件組 1 的 1～2 個雙北行政區或捷運站！'); return; }}
        const min1 = document.getElementById('c1-min').value || '8000';
        const max1 = document.getElementById('c1-max').value || '18000';
        const z2 = document.getElementById('c2-z').value.trim();
        const min2 = document.getElementById('c2-min').value || '10000';
        const max2 = document.getElementById('c2-max').value || '20000';
        const z3 = document.getElementById('c3-z').value.trim();
        const min3 = document.getElementById('c3-min').value || '12000';
        const max3 = document.getElementById('c3-max').value || '22000';
        const fa = document.getElementById('filter-agent-chk').checked ? '過濾仲介' : '全收';

        let parts = [`通行證 ${{z1}} ${{min1}}-${{max1}}`];
        if (z2) parts.push(`${{z2}} ${{min2}}-${{max2}}`);
        if (z3) parts.push(`${{z3}} ${{min3}}-${{max3}}`);
        parts.push(fa);
        const cmd = parts.join(' / ');

        if (navigator.clipboard) navigator.clipboard.writeText(cmd).catch(() => {{}});
        alert('✅ 已免費產生並複製您的「急件搶房通行證」指令：\\n\\n' + cmd + '\\n\\n請直接貼上發送給 LINE 機器人，立即開通 5 分鐘極速推播！');
      }}

      function renderHouseCats() {{
        const cats = ['全部', '591房屋交易網', 'PTT 單一物件原文', '新北', '台北'];
        document.getElementById('house-cats').innerHTML = cats.map(c =>
          `<button type="button" class="cat-pill ${{curZone === c ? 'active' : ''}}" onclick="setZone('${{c}}')">${{c}}</button>`
        ).join('');
      }}

      function setZone(z) {{ curZone = z; renderHouseCats(); renderHouses(); }}

      function renderHouses() {{
        const hideDup = document.getElementById('hide-dup-list').checked;
        document.getElementById('houses-box').innerHTML = HOUSES.map(h => {{
          if (hideDup && h.is_dup) return '';
          if (curZone !== '全部' && !(h.area + h.title + h.source).includes(curZone)) return '';
          const rentStr = isNaN(Number(h.rent)) ? h.rent : 'NT$ ' + Number(h.rent).toLocaleString() + ' / 月';
          return `<div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span style="background:#ECFDF5;color:#065F46;font-size:11px;font-weight:900;padding:3px 9px;border-radius:8px;">📡 ${{h.source}} · ${{h.area}}</span>
              <span style="font-size:11px;color:#64748B;font-weight:700;">${{h.spec}}</span>
            </div>
            <div style="font-size:16px;font-weight:900;margin-top:8px;line-height:1.4;">${{h.title}}</div>
            <div style="font-size:12px;font-weight:800;margin-top:6px;">🤖 AI防雷：${{h.tag}}</div>
            <div style="margin-top:8px;"><span class="rent-price">${{rentStr}}</span></div>
            <div class="btn-row">
              <button type="button" class="btn btn-emerald" onclick="window.open('/house/' + encodeURIComponent('${{h.id}}'), '_blank')">👉 查看物件詳情與防雷報告</button>
            </div>
          </div>`;
        }}).join('');
      }}
      async function toggleDecibel() {{
        const btn = document.getElementById('mic-btn');
        if (micStream) {{
          micStream.getTracks().forEach(t => t.stop());
          micStream = null; clearInterval(micTimer);
          btn.innerText = '🎤 啟動現場分貝實測'; return;
        }}
        try {{
          micStream = await navigator.mediaDevices.getUserMedia({{ audio: true }});
          const ctx = new (window.AudioContext || window.webkitAudioContext)();
          const src = ctx.createMediaStreamSource(micStream);
          const analyser = ctx.createAnalyser();
          analyser.fftSize = 256; src.connect(analyser);
          const data = new Uint8Array(analyser.frequencyBinCount);
          btn.innerText = '⏹️ 停止分貝檢測';
          micTimer = setInterval(() => {{
            analyser.getByteFrequencyData(data);
            const avg = data.reduce((a, b) => a + b, 0) / data.length;
            const db = Math.min(95, Math.max(32, Math.round(35 + avg * 0.65)));
            document.getElementById('db-val').innerText = db + ' dB';
            document.getElementById('db-advice').innerText = db <= 50 ? '🟢 環境極度安靜（圖書館等級）' : (db <= 65 ? '🟡 一般生活音量（建議確認氣密窗）' : '🔴 噪音偏高警告（鄰近大馬路或施工）');
          }}, 300);
        }} catch (e) {{ alert('請允許瀏覽器使用麥克風權限即可進行現場分貝實測！'); }}
      }}

      function startCompass() {{
        if (window.DeviceOrientationEvent) {{
          window.addEventListener('deviceorientation', e => {{
            const alpha = e.webkitCompassHeading || (360 - (e.alpha || 0));
            const deg = Math.round(alpha) % 360;
            document.getElementById('deg-val').innerText = deg + '°';
            let dir = '正北（採光柔和偏涼）';
            if (deg >= 45 && deg < 135) dir = '🟢 朝東（晨光充足、下午不西曬）';
            else if (deg >= 135 && deg < 225) dir = '🟢 朝南帝王座向（冬暖夏涼通風佳）';
            else if (deg >= 225 && deg < 315) dir = '🔴 朝西（下午西曬強烈，冷氣電費較高）';
            document.getElementById('dir-advice').innerText = dir;
          }});
        }} else {{ alert('您的裝置不支援電子羅盤感測器'); }}
      }}

      function scanContract() {{
        const txt = document.getElementById('contract-in').value.trim();
        if (!txt) return;
        let warns = [];
        if (txt.includes('補助') || txt.includes('租補')) warns.push('🚫【違法無效條款】依內政部住宅租賃定型化契約，房東不得禁止房客申請租金補貼，該約定依法無效！');
        if (txt.includes('報稅') || txt.includes('稅金')) warns.push('🚫【違法無效條款】房東不得約定租賃所得稅由房客負擔，或禁止申報租金扣抵所得稅！');
        if (txt.includes('戶籍') || txt.includes('遷入')) warns.push('🚫【違法無效條款】房東不得限制房客遷入戶籍！');
        if (txt.includes('3個月') || txt.includes('三個月') || txt.includes('沒收全部押金')) warns.push('⚠️【違約金過高警告】法定提前終止租約違約金最高不得超過「1個月租金」，押金最高不得超過「2個月租金」！');
        document.getElementById('contract-res').innerHTML = warns.length > 0
          ? '<div style="background:#FEF2F2;border:1px solid #FCA5A5;color:#991B1B;padding:12px;border-radius:12px;">' + warns.join('<br><br>') + '</div>'
          : '<div style="background:#ECFDF5;border:1px solid #86EFAC;color:#065F46;padding:12px;border-radius:12px;">✅ 未檢出明顯違反內政部定型化契約紅線條款。</div>';
      }}

      function renderInspect() {{
        const saved = JSON.parse(localStorage.getItem('tp_inspect_v1') || '[]');
        document.getElementById('check-score').innerText = saved.length + ' / 12 項已確認';
        document.getElementById('inspect-list').innerHTML = INSPECT_ITEMS.map((t, i) => {{
          const ok = saved.includes(i);
          return `<div class="check-item" onclick="toggleInspect(${{i}})" style="color:${{ok ? '#059669' : '#0F172A'}};">
            <input type="checkbox" ${{ok ? 'checked' : ''}} style="width:18px;height:18px;"/><span>${{t}}</span></div>`;
        }}).join('');
      }}

      function toggleInspect(i) {{
        let saved = JSON.parse(localStorage.getItem('tp_inspect_v1') || '[]');
        saved = saved.includes(i) ? saved.filter(x => x !== i) : [...saved, i];
        localStorage.setItem('tp_inspect_v1', JSON.stringify(saved)); renderInspect();
      }}

      function calcRentalCost() {{
        const sub = parseInt(document.getElementById('subsidy-city').value, 10) || 0;
        const rent = parseInt(document.getElementById('rent-in').value, 10) || 0;
        const kwh = parseInt(document.getElementById('kwh-in').value, 10) || 0;
        const rate = parseFloat(document.getElementById('rate-in').value) || 5.0;
        const landlordElec = Math.round(kwh * rate);
        const taipowerElec = Math.round(kwh * 2.8);
        const diffYear = Math.max(0, (landlordElec - taipowerElec) * 12);
        const total = Math.max(0, rent - sub + landlordElec);
        document.getElementById('real-cost').innerText = 'NT$ ' + total.toLocaleString() + ' / 月';
        document.getElementById('elec-diff').innerText = `每月電費約 $${{landlordElec}}（比台電平均費率一年多付約 $${{diffYear.toLocaleString()}} 元）`;
      }}

      function copyDeal(code, url, btn) {{
        if (code && navigator.clipboard) navigator.clipboard.writeText(code).catch(() => {{}});
        btn.innerText = '✅ 已複製碼！跳轉中...';
        setTimeout(() => {{ window.open(toExtUrl(url, '雙北 租屋 居家好物'), '_blank'); }}, 400);
      }}

      function renderDeals() {{
        document.getElementById('deals-box').innerHTML = DEALS.map(d => `<div class="card">
          <span style="background:#DBEAFE;color:#1E40AF;font-size:11px;font-weight:900;padding:3px 9px;border-radius:8px;">🛋️ ${{d.cat}}</span>
          <div style="font-size:16px;font-weight:900;margin-top:8px;">${{d.title}}</div>
          <div style="font-size:12px;color:#475569;margin-top:4px;">${{d.desc}}</div>
          <div style="margin-top:8px;"><span class="rent-price">NT$ ${{d.sale_price}}</span> <span style="font-size:12px;color:#94A3B8;text-decoration:line-through;">原價 $${{d.orig_price}}</span></div>
          <div class="btn-row"><button type="button" class="btn btn-amber" onclick="copyDeal('${{d.code}}', '${{d.url}}', this)">📋 複製碼並搶購</button></div>
        </div>`).join('');
      }}

      function switchTab(t, el) {{ document.querySelectorAll('.page').forEach(x => x.classList.remove('active')); document.querySelectorAll('.tab').forEach(x => x.classList.remove('active')); document.getElementById('page-' + t).classList.add('active'); el.classList.add('active'); }}
      updatePlatLinks(); renderHouseCats(); renderHouses(); renderInspect(); calcRentalCost(); renderDeals();
    </script></body></html>"""
    return HTMLResponse(content=html)
def get_house_detail_url(h: dict) -> str:
    hid = urllib.parse.quote(str(h.get("id", "NT01")))
    return f"{RENDER_BASE_URL}/house/{hid}?openExternalBrowser=1"

def make_rental_carousel_card():
    S = chr(47)
    houses, _, sub_cnt = fetch_rental_data()
    top_h = next(iter(houses), {"id": "NT01"})
    h_title = str(top_h.get("title", "雙北捷運沿線・台電計費可租補精選好房"))[:60] or "雙北捷運沿線精選好房"
    h_tag = str(top_h.get("tag", "🟢台電計費 🟢可申請租補"))[:60] or "🟢台電計費 🟢可申請租補"
    h_url = get_house_detail_url(top_h)
    raw_home = HOME_AFFILIATE_URL.strip() if HOME_AFFILIATE_URL.strip().startswith("http") else "https://shopee.tw"
    safe_home_url = urllib.parse.quote(raw_home, safe=":/?&=%#+-_.")

    app_uri = f"{RENDER_BASE_URL}/rental_app?openExternalBrowser=1"
    share_msg = urllib.parse.quote(
        f"🏠【雙北急件搶房雷達 · 免費開通通行證神器】\n"
        f"⚡ 聚合 591、樂居、好房網、PTT、FB 社團，好房上架 5 分鐘內每區推播 10 間！\n"
        f"🎙️ 內建現場分貝噪音儀、羅盤採光儀、定型化契約掃描器與電費租補試算！\n"
        f"👉 免費領取通行證：\n{app_uri}"
    )
    share_uri = f"https:{S}{S}line.me{S}R{S}share?text={share_msg}"

    bubble_1 = BubbleContainer(
        size="mega",
        header=BoxComponent(layout="vertical", background_color="#064E3B", padding_all="16px", contents=[
            TextComponent(text="🏠 雙北急件搶房雷達 Pro", weight="bold", size="md", color="#FFFFFF", wrap=True),
            TextComponent(text=f"⚡ 免費開通通行證 · {sub_cnt} 人正在搶先看房", size="xs", color="#FDE68A", weight="bold", wrap=True, margin="xs")
        ]),
        body=BoxComponent(layout="vertical", spacing="sm", background_color="#F8FAFC", contents=[
            TextComponent(text=f"🔥 最新釋出：{h_title}", size="xs", color="#064E3B", weight="bold", wrap=True),
            BoxComponent(layout="vertical", background_color="#ECFDF5", corner_radius="10px", padding_all="10px", contents=[
                TextComponent(text=f"🤖 AI體檢：{h_tag}", size="xs", color="#065F46", weight="bold", wrap=True)
            ])
        ]),
        footer=BoxComponent(layout="vertical", spacing="sm", background_color="#FFFFFF", contents=[
            ButtonComponent(style="primary", color="#047857", height="sm", action=URIAction(label="🎫 免費設定3組條件 ＆ 看房黑科技", uri=app_uri)),
            BoxComponent(layout="horizontal", spacing="sm", contents=[
                ButtonComponent(style="primary", color="#D97706", height="sm", action=URIAction(label="👉 打開原物件網頁", uri=h_url)),
                ButtonComponent(style="secondary", height="sm", action=MessageAction(label="📡 精選10間", text="最新好房"))
            ]),
            BoxComponent(layout="horizontal", spacing="sm", contents=[
                ButtonComponent(style="secondary", height="sm", action=MessageAction(label="📍 新北物件", text="新北")),
                ButtonComponent(style="secondary", height="sm", action=MessageAction(label="📍 台北物件", text="台北"))
            ])
        ])
    )

    bubble_2 = BubbleContainer(
        size="mega",
        header=BoxComponent(layout="vertical", background_color="#0F766E", padding_all="16px", contents=[
            TextComponent(text="🛋️ 雙北入厝神券 ＆ 分享好友", weight="bold", size="md", color="#FFFFFF", wrap=True),
            TextComponent(text="除濕機、獨立筒床墊、光纖網路現折優惠", size="xs", color="#FDE68A", weight="bold", wrap=True, margin="xs")
        ]),
        body=BoxComponent(layout="vertical", spacing="xs", background_color="#F8FAFC", contents=[
            TextComponent(text="👈 向左滑動返回「雙北急件搶房雷達 Pro」", size="xxs", color="#475569", weight="bold")
        ]),
        footer=BoxComponent(layout="vertical", spacing="sm", background_color="#FFFFFF", contents=[
            ButtonComponent(style="primary", color="#1E3A8A", height="sm", action=URIAction(label="🛒 領取搬家居家折價神券", uri=safe_home_url)),
            ButtonComponent(style="primary", color="#064E3B", height="sm", action=URIAction(label="💌 免費分享搶房神器給好友", uri=share_uri))
        ])
    )
    return CarouselContainer(contents=[bubble_1, bubble_2])

@app.post("/callback")
async def callback(request: Request):
    sig = request.headers.get("X-Line-Signature", "")
    body = await request.body()
    try:
        handler.handle(body.decode("utf-8"), sig)
    except InvalidSignatureError:
        raise HTTPException(status_code=400, detail="Invalid signature")
    return "OK"

@handler.add(FollowEvent)
def on_follow(event):
    card = make_rental_carousel_card()
    line_bot_api.reply_message(event.reply_token, FlexSendMessage(alt_text="🏠 雙北急件搶房雷達已啟動（免費領取通行證）", contents=card))

def get_user_name(uid: str):
    try:
        return line_bot_api.get_profile(uid).display_name
    except Exception:
        return "雙北租客"
@handler.add(MessageEvent, message=TextMessage)
def on_text(event):
    uid = event.source.user_id
    txt = event.message.text.strip()
    app_uri = f"{RENDER_BASE_URL}/rental_app?openExternalBrowser=1"

    try:
        houses, _, _ = fetch_rental_data()
        clean_houses = [h for h in houses if not h.get("is_dup")]

        if txt.startswith("通行證"):
            raw = txt.replace("通行證", "", 1).strip()
            segs = [s.strip() for s in raw.split("/") if s.strip()]
            filter_agent = "Y"
            cond_strs = []
            target_zones = []
            for seg in segs:
                if "過濾仲介" in seg:
                    filter_agent = "Y"
                elif "全收" in seg:
                    filter_agent = "N"
                else:
                    m = re.search(r'(.+?)\s+(\d+)\s*[-~～]\s*(\d+)', seg)
                    if m:
                        z_list = [z.strip() for z in re.split(r'[,，、\s]+', m.group(1)) if z.strip()][:2]
                        target_zones.extend(z_list)
                        zones = ",".join(z_list)
                        cond_strs.append(f"{zones}|{m.group(2)}|{m.group(3)}")
            if not cond_strs:
                line_bot_api.reply_message(event.reply_token, TextSendMessage(text=f"⚠️ 格式提示：請輸入例如「通行證 永和 9000-16000 / 板橋,新埔 12000-19000 / 過濾仲介」，或直接點下方網頁一鍵產生：\n{app_uri}"))
                return
            c1 = cond_strs[0] if len(cond_strs) > 0 else ""
            c2 = cond_strs[1] if len(cond_strs) > 1 else ""
            c3 = cond_strs[2] if len(cond_strs) > 2 else ""
            uname = get_user_name(uid)
            call_sheet({"action": "subscribe_v2", "user_id": uid, "user_name": uname, "c1": c1, "c2": c2, "c3": c3, "filter_agent": filter_agent})

            matched = [h for h in clean_houses if any(z in (h.get("area", "") + h.get("title", "")) for z in target_zones)]
            others = [h for h in clean_houses if h not in matched]
            show_list = (matched + others)[:10]

            lines = [
                f"🎉 恭喜 {uname}！已為您【免費開通】雙北急件搶房通行證！\n"
                f"📌 監控條件 1：{c1}" + (f"\n📌 監控條件 2：{c2}" if c2 else "") + (f"\n📌 監控條件 3：{c3}" if c3 else "") + "\n"
                f"⚡ 以下立即為您送上首批精選 {len(show_list)} 間（優先鎖定 {'、'.join(target_zones)}）："
            ]
            for idx, h in enumerate(show_list, 1):
                detail_u = get_house_detail_url(h)
                lines.append(f"\n{idx}. [{h.get('area','')}] {h.get('title','')}\n   💰 月租：{h.get('rent','')}｜🤖 {h.get('tag','')}\n   👉 查看物件詳情與防雷：{detail_u}")
            lines.append(f"\n🎙️ 開啟現場分貝儀／羅盤採光儀／契約掃描器：\n{app_uri}")
            line_bot_api.reply_message(event.reply_token, TextSendMessage(text="\n".join(lines)))
            return

        if txt in ["最新好房", "最新列表", "好房", "精選10間"]:
            show_list = clean_houses[:10]
            lines = [f"📡【雙北跨 5 大平台・最新精選 {len(show_list)} 間物件】"]
            for idx, h in enumerate(show_list, 1):
                detail_u = get_house_detail_url(h)
                lines.append(f"\n{idx}. [{h.get('area','')}] {h.get('title','')}\n   💰 月租：{h.get('rent','')}｜🤖 {h.get('tag','')}\n   👉 查看物件詳情與防雷：{detail_u}")
            lines.append(f"\n🎫 免費設定 3 組捷運線搶先通知 ＆ 看房工具箱：\n{app_uri}")
            line_bot_api.reply_message(event.reply_token, TextSendMessage(text="\n".join(lines)))
            return

        if txt in ["新北", "新北市", "新北物件"]:
            matched = [h for h in clean_houses if any(z in (h.get("area", "") + h.get("title", "")) for z in NEW_TAIPEI_ZONES)]
            show_list = matched[:10]
            lines = [f"📍【新北市精選 {len(show_list)} 間物件・專屬防雷詳情】"]
            for idx, h in enumerate(show_list, 1):
                detail_u = get_house_detail_url(h)
                lines.append(f"\n{idx}. [{h.get('area','')}] {h.get('title','')}\n   💰 月租：{h.get('rent','')}｜🤖 {h.get('tag','')}\n   👉 查看物件詳情與防雷：{detail_u}")
            lines.append(f"\n🎫 免費設定 5 分鐘搶先通知：\n{app_uri}")
            line_bot_api.reply_message(event.reply_token, TextSendMessage(text="\n".join(lines)))
            return

        if txt in ["台北", "臺北", "台北市", "臺北市", "台北物件", "北市"]:
            matched = [h for h in clean_houses if any(z in (h.get("area", "") + h.get("title", "")) for z in TAIPEI_ZONES)]
            show_list = matched[:10]
            lines = [f"📍【台北市精選 {len(show_list)} 間物件・專屬防雷詳情】"]
            for idx, h in enumerate(show_list, 1):
                detail_u = get_house_detail_url(h)
                lines.append(f"\n{idx}. [{h.get('area','')}] {h.get('title','')}\n   💰 月租：{h.get('rent','')}｜🤖 {h.get('tag','')}\n   👉 查看物件詳情與防雷：{detail_u}")
            lines.append(f"\n🎫 免費設定 5 分鐘搶先通知：\n{app_uri}")
            line_bot_api.reply_message(event.reply_token, TextSendMessage(text="\n".join(lines)))
            return

        matched = [h for h in clean_houses if any(k in (h.get("area", "") + h.get("title", "")) for k in [txt]) and len(txt) >= 2]
        if matched or any(z in txt for z in ALL_ZONES):
            others = [h for h in clean_houses if h not in matched]
            show_list = (matched + others)[:10]
            lines = [f"🔍 為您找到雙北「{txt}」最新精選物件（滿額 {len(show_list)} 間）："]
            for idx, h in enumerate(show_list, 1):
                detail_u = get_house_detail_url(h)
                lines.append(f"\n{idx}. [{h.get('area','')}] {h.get('title','')}\n   💰 月租：{h.get('rent','')}｜🤖 {h.get('tag','')}\n   👉 查看物件詳情與防雷：{detail_u}")
            lines.append(f"\n🎫 免費設定 5 分鐘搶先通知：\n{app_uri}")
            line_bot_api.reply_message(event.reply_token, TextSendMessage(text="\n".join(lines)))
            return

        card = make_rental_carousel_card()
        line_bot_api.reply_message(event.reply_token, FlexSendMessage(alt_text="🏠 雙北急件搶房雷達 Pro", contents=card))
    except Exception as e:
        line_bot_api.push_message(uid, TextSendMessage(text=f"🏠 雙北租屋雷達提示：{str(e)[:80]}"))
