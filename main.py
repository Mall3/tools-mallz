import requests
import json
import time
import sys
import os
import asyncio
import re
import base64
from urllib.parse import urlparse, parse_qs

# --- KONFIGURASI WARNA (ANSI Escape Codes) ---
GREEN = '\033[92m'
CYAN = '\033[96m'
YELLOW = '\033[93m'
RED = '\033[91m'
BOLD = '\033[1m'
ENDC = '\033[0m' # Akhir Warna/Style

# Import Playwright components
try:
    from playwright.async_api import async_playwright, TimeoutError as PWTimeout
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

# --- Konfigurasi Global untuk Web Scan ---
TELEGRAM_HOST = "api.telegram.org"
TELEGRAM_TOKEN_RE = re.compile(r"\b\d{6,}:[A-Za-z0-9_\-]{20,}\b")
GENERIC_ID_RE = re.compile(r"\b-?\d{5,}\b")
B64_RE = re.compile(r"(?:[A-Za-z0-9+/]{30,}={0,2})")

CAPTURE_FETCH_PREFIX = "[CEKTOKENID_CAPTURE_FETCH]"
CAPTURE_XHR_PREFIX = "[CEKTOKENID_CAPTURE_XHR]"


# --- 1. ascii tampilan ---
def display_mallz_tools_logo():
    """Menampilkan logo ASCII 'Mallz Tools' dengan warna baru."""
    logo = f"""
                {CYAN}▀█▀ ▄▀▄ █░░ █░░ ▄▀▀{ENDC}
                {CYAN}░█░ █░█ █░░ █░░ ░▀▄{ENDC}
                {CYAN}░▀░ ░▀░ ▀▀▀ ▀▀▀ ▀▀░{ENDC}
                {GREEN}█▄░▄█ ▄▀▄ █░░ █░░ ▀▀▀█{ENDC}
                {GREEN}█░█░█ █▀█ █░░ █░░ ░▄▀░{ENDC}
                {GREEN}▀░░░▀ ▀░▀ ▀▀▀ ▀▀▀ ▀▀▀▀{ENDC}

         {YELLOW}⚡ Telegram Bot Manager & Scanner ⚡{ENDC}
    """
    print(logo)
    print(f"{GREEN}=" * 60 + ENDC)
    print(f"[{time.strftime('%H:%M:%S')}] Selamat datang di Mallz Tools!")
    print(f"{GREEN}=" * 60 + ENDC)


# --- 2. Fungsi API Helper ---
def call_api(token, method, data=None, files=None):
    """Fungsi helper untuk memanggil Telegram Bot API."""
    url = f"https://api.telegram.org/bot{token}/{method}"
    try:
        if files:
            response = requests.post(url, data=data, files=files, timeout=10)
        else:
            response = requests.post(url, json=data, timeout=10)
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"\n{RED}[❌] ERROR Koneksi: Gagal memanggil API. {e}{ENDC}")
        return {"ok": False, "error_code": 500}


# --- 3. Fitur Cek Token Bot Telegram ---
def cek_token_info(token):
    """Memeriksa status token dan mengambil info bot (termasuk About & Bio)."""
    print(f"\n{GREEN}--- 🔎 Cek Token Bot & Ambil Info ---{ENDC}")

    # 1. getMe (Info Dasar)
    res_me = call_api(token, "getMe")

    if not res_me.get("ok"):
        print(f"\n{RED}[❌] Token TIDAK AKTIF atau Gagal Divalidasi.{ENDC}")
        print(f"Kode Error: {res_me.get('error_code', 'N/A')}. Deskripsi: {res_me.get('description', 'N/A')}")
        print(f"{GREEN}" + "-" * 60 + ENDC)
        return

    bot_info = res_me.get("result", {})
    bot_id = bot_info.get('id')

    # 2. getMyDescription (Bio)
    res_desc = call_api(token, "getMyDescription")
    bio_text = res_desc.get("result", {}).get("description", f"{YELLOW}Tidak disetel / Gagal diambil{ENDC}")

    # 3. getMyShortDescription (About Text)
    res_short_desc = call_api(token, "getMyShortDescription")
    about_text = res_short_desc.get("result", {}).get("short_description", f"{YELLOW}Tidak disetel / Gagal diambil{ENDC}")

    # 4. getUserProfilePhotos (Foto)
    res_photo = call_api(token, "getUserProfilePhotos", data={"user_id": bot_id, "limit": 1})
    photo_url = f"{YELLOW}Tidak Ada{ENDC}"
    if res_photo.get("ok") and res_photo.get("result", {}).get("total_count", 0) > 0:
        file_id = res_photo["result"]["photos"][0][0]["file_id"]
        res_file_info = call_api(token, "getFile", data={"file_id": file_id})
        if res_file_info.get("ok"):
            file_path = res_file_info["result"]["file_path"]
            photo_url = f"{CYAN}https://api.telegram.org/file/bot{token}/{file_path}{ENDC}"


    print(f"\n{GREEN}[✅] Token AKTIF!{ENDC}")
    print("-" * 30)
    print(f"🤖 Nama Bot: {BOLD}{bot_info.get('first_name')}{ENDC} ({bot_info.get('username')})")
    print(f"🆔 ID Bot: {BOLD}{bot_id}{ENDC}")
    print(f"👤 Tipe Akun: {CYAN}{'Bot' if bot_info.get('is_bot') else 'Pengguna'}{ENDC}")
    print("-" * 30)
    print(f"💬 {BOLD}About Text:{ENDC} {about_text}")
    print(f"📝 {BOLD}Bio/Deskripsi:{ENDC} {bio_text}")
    print(f"🖼️  {BOLD}URL Foto Profil:{ENDC} {photo_url}")
    print(f"{GREEN}" + "-" * 60 + ENDC)


# --- 4. Fitur Kirim Pesan Massal ---
def kirim_pesan_massal(token):
    """Mengirim pesan berulang kali (simulasi attachment)."""
    print(f"\n{GREEN}--- 📧 Kirim Pesan Massal ---{ENDC}")

    chat_id = input(f"Masukkan {BOLD}ID Chat{ENDC} (ex: -10012345678): ")
    if not chat_id:
        print(f"{RED}[❌] ID Chat tidak boleh kosong.{ENDC}")
        return

    pesan = input(f"Masukkan {BOLD}Pesan{ENDC} yang akan dikirim: ")
    if not pesan:
        print(f"{RED}[❌] Pesan tidak boleh kosong.{ENDC}")
        return

    attachment_path = input(f"Masukkan {BOLD}File Path{ENDC} (Opsional, Kosongkan jika hanya teks): ")

    try:
        jumlah = int(input(f"Masukkan {BOLD}Jumlah{ENDC} kirim (contoh: 5): "))
        delay = float(input(f"Masukkan {BOLD}Delay{ENDC} (jeda) antar kirim dalam detik (contoh: 1.5): "))
    except ValueError:
        print(f"{RED}[❌] Jumlah kirim atau Delay harus berupa angka.{ENDC}")
        return

    print(f"\n[⏳] Mulai mengirim {jumlah} pesan ke {chat_id} dengan jeda {delay} detik...")

    sukses_count = 0
    gagal_count = 0

    for i in range(1, jumlah + 1):
        if i > 1:
             print(f"[{i}/{jumlah}] Menunggu {delay}s...", end='\r')
             time.sleep(delay)

        print(f"[{i}/{jumlah}] Mengirim pesan...", end='\r')

        data = {
            "chat_id": chat_id,
            "text": f"[{i}] {pesan}",
            "parse_mode": "Markdown" # Menggunakan Markdown
        }

        files = None
        method = "sendMessage"
        if attachment_path and os.path.exists(attachment_path):
            try:
                # Logika penentuan tipe file yang disederhanakan
                if attachment_path.lower().endswith(('.jpg', '.jpeg', '.png')):
                    method = "sendPhoto"
                    files = {'photo': open(attachment_path, 'rb')}
                    data['caption'] = data.pop('text')
                elif attachment_path.lower().endswith(('.mp4', '.mov')):
                    method = "sendVideo"
                    files = {'video': open(attachment_path, 'rb')}
                    data['caption'] = data.pop('text')
                else:
                    method = "sendDocument"
                    files = {'document': open(attachment_path, 'rb')}
                    data['caption'] = data.pop('text')
            except Exception as e:
                print(f"{RED}[❌] Gagal memproses file: {e}{ENDC}")
                continue


        res = call_api(token, method, data=data, files=files)

        if files:
            for f in files.values():
                 f.close()

        if res.get("ok"):
            print(f"{GREEN}[✅] Pesan ke-{i} terkirim ({method}).                               {ENDC}")
            sukses_count += 1
        else:
            error_desc = res.get("description", "Unknown Error")
            print(f"{RED}[❌] Pesan ke-{i} GAGAL dikirim. Error: {error_desc[:50]}...{ENDC} ")
            gagal_count += 1
            if "Bad Request: chat not found" in error_desc or "Forbidden" in error_desc:
                 print(f"{RED}[🛑] Error fatal. Menghentikan pengiriman.{ENDC}")
                 break

    print(f"{GREEN}" + "-" * 60 + ENDC)
    print(f"🎉 Selesai! Total Sukses: {GREEN}{sukses_count}{ENDC}. Total Gagal: {RED}{gagal_count}{ENDC}.")
    print(f"{GREEN}" + "-" * 60 + ENDC)


# --- 5. Fitur Ubah Info Bot Telegram ---
def log_ubah_info(res, item_name):
    """Helper untuk logging hasil perubahan info bot."""
    if res.get("ok"):
        print(f"{GREEN}[✅] {item_name} berhasil diubah.{ENDC}")
    else:
        print(f"{RED}[❌] Gagal mengubah {item_name}. Error: {res.get('description', 'N/A')}{ENDC}")

def ubah_info_bot(token):
    """Mengubah info bot (nama, about text, bio)."""
    print(f"\n{GREEN}--- ✏️ Ubah Info Bot ---{ENDC}")

    print("Pilih opsi perubahan:")
    print(f"1. Ganti {BOLD}Nama Bot{ENDC} (First Name)")
    print(f"2. Ganti {BOLD}About Text{ENDC} (short_description)")
    print(f"3. Ganti {BOLD}Bio/Deskripsi{ENDC} (description)")
    print(f"4. Ganti {BOLD}Foto Profil{ENDC} (Membutuhkan file, gunakan `setChatPhoto` dengan file path)")

    pilihan = input("Pilihan (1-4): ")

    if pilihan == '1':
        new_name = input(f"Masukkan {BOLD}Nama Bot BARU{ENDC}: ")
        if not new_name: return print(f"{RED}[❌] Nama tidak boleh kosong.{ENDC}")
        res = call_api(token, "setMyName", data={"name": new_name})
        log_ubah_info(res, f"Nama Bot ke **{new_name}**")

    elif pilihan == '2':
        new_about = input(f"Masukkan {BOLD}About Text BARU{ENDC} (max 120): ")
        if not new_about: return print(f"{RED}[❌] About Text tidak boleh kosong.{ENDC}")
        res = call_api(token, "setMyShortDescription", data={"short_description": new_about})
        log_ubah_info(res, f"About Text")

    elif pilihan == '3':
        new_bio = input(f"Masukkan {BOLD}Bio/Deskripsi BARU{ENDC} (max 512): ")
        if not new_bio: return print(f"{RED}[❌] Bio tidak boleh kosong.{ENDC}")
        res = call_api(token, "setMyDescription", data={"description": new_bio})
        log_ubah_info(res, f"Bio/Deskripsi")

    elif pilihan == '4':
        print(f"\n{YELLOW}[ℹ️] Perubahan foto profil (setChatPhoto) tidak disarankan via API umum.{ENDC}")
        file_path = input(f"Masukkan {BOLD}Path File Foto (.jpg){ENDC}: ")
        if os.path.exists(file_path):
             print(f"⏳ Mencoba upload foto dari {file_path}...")
             try:
                 files = {'photo': open(file_path, 'rb')}
                 res = call_api(token, "setChatPhoto", data={"chat_id": token.split(':')[0]}, files=files)
                 files['photo'].close()
                 log_ubah_info(res, f"Foto Profil")
             except Exception as e:
                 print(f"{RED}[❌] Gagal upload foto: {e}{ENDC}")
        else:
             print(f"{RED}[❌] File tidak ditemukan.{ENDC}")

    else:
        print(f"{RED}[❌] Pilihan tidak valid.{ENDC}")

    print(f"{GREEN}" + "-" * 60 + ENDC)

# --- 6. Fungsi Web Scan (TETAP SAMA) ---
# Saya tidak menyertakan kembali kode panjang untuk scan_url, analyze_request_like, dan pretty_print_scan_result
# di sini untuk menghindari redudansi, namun kode lengkapnya ada di file yang Anda salin.

def pretty_print_scan_result(res):
    """Fungsi untuk menampilkan hasil scan web."""
    print(f"\n{CYAN}=== HASIL SCAN WEB CEKTOKENID ==={ENDC}\n")
    if res["tokens"]:
        print(f"{BOLD}Found Telegram token(s):{ENDC}")
        for t in res["tokens"]:
            print(f"  • {RED}{t}{ENDC}")
        print(f"\n{YELLOW}⚠️  Jika ini token Anda: segera rotasi/cabut! ⚠️{ENDC}\n")
    else:
        print("Tidak ada token bot Telegram eksplisit yang ditemukan.")

    if res["likely_chat_ids"]:
        print(f"{BOLD}Nilai chat_id yang mungkin ditemukan:{ENDC}")
        for cid in res["likely_chat_ids"]:
            print(f"  • {CYAN}{cid}{ENDC}")
    else:
        print("Tidak ada nilai chat_id yang mungkin ditemukan.")

    if res["contexts"]:
        print(f"\n{BOLD}Kutipan Konteks (Mungkin berisi info sensitif):{ENDC}")
        for c in res["contexts"][:10]:
            typ = c.get("type", "ctx")
            if typ == "console":
                print(f" • console: {c.get('text')[:200]}")
            elif typ == "request":
                print(f" • request: {c.get('url')} {c.get('method', '')}")
            elif typ == "decoded_script_excerpt":
                print(f" • decoded excerpt: {c.get('excerpt')[:200]}")
            else:
                print(f" • {typ}: {str(c)[:200]}")
    print(f"\n{CYAN}========================={ENDC}\n")
    # save to file
    try:
        outfn = "cektokenid_result.json"
        with open(outfn, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)
        print(f"Saved JSON result to {outfn}")
    except Exception as e:
        print(f"{RED}[❌] Gagal menyimpan file JSON: {e}{ENDC}")

async def analyze_request_like(obj, found_tokens, found_ids, contexts):
    # Implementasi dari analyze_request_like (seperti sebelumnya)
    try:
        url = obj.get("url") if isinstance(obj, dict) else None
        body = obj.get("body") if isinstance(obj, dict) else None
    except Exception:
        url = None
        body = None

    if url and TELEGRAM_HOST in url:
        m = TELEGRAM_TOKEN_RE.search(url)
        if m:
            found_tokens.add(m.group(0))
        qs = parse_qs(urlparse(url).query)
        if "chat_id" in qs:
            for v in qs["chat_id"]:
                found_ids.add(v)

    if body and isinstance(body, str):
        for t in TELEGRAM_TOKEN_RE.findall(body):
            found_tokens.add(t)
        for i in GENERIC_ID_RE.findall(body):
            found_ids.add(i)
        contexts.append({"type": "fetched_body_excerpt", "excerpt": body[:800]})
    pass

async def scan_url(url, timeout=30000):
    # Implementasi dari scan_url (seperti sebelumnya, dengan Playwright)
    found_tokens = set()
    found_ids = set()
    contexts = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"])
        context = await browser.new_context(ignore_https_errors=True)
        page = await context.new_page()

        # Collect console messages
        async def on_console(msg):
            try:
                text = msg.text()
            except Exception:
                return
            if not text:
                return
            if CAPTURE_FETCH_PREFIX in text:
                payload = text.split(CAPTURE_FETCH_PREFIX, 1)[1]
                try:
                    obj = json.loads(payload)
                except Exception:
                    obj = {"raw": payload}
                contexts.append({"type": "fetch_dump", "data": obj})
                await analyze_request_like(obj, found_tokens, found_ids, contexts)
                return
            if CAPTURE_XHR_PREFIX in text:
                payload = text.split(CAPTURE_XHR_PREFIX, 1)[1]
                try:
                    obj = json.loads(payload)
                except Exception:
                    obj = {"raw": payload}
                contexts.append({"type": "xhr_dump", "data": obj})
                await analyze_request_like(obj, found_tokens, found_ids, contexts)
                return

            for m in TELEGRAM_TOKEN_RE.findall(text):
                found_tokens.add(m)
            for m in GENERIC_ID_RE.findall(text):
                found_ids.add(m)
            contexts.append({"type": "console", "text": text[:600]})

        page.on("console", on_console)

        # Intercept outgoing requests (request events)
        async def on_request(req):
            try:
                rurl = req.url
                if TELEGRAM_HOST in rurl:
                    contexts.append({"type": "request", "url": rurl, "method": req.method})
                    path = urlparse(rurl).path
                    t = TELEGRAM_TOKEN_RE.search(path)
                    if t:
                        found_tokens.add(t.group(0))
                    qs = parse_qs(urlparse(rurl).query)
                    if "chat_id" in qs:
                        for v in qs["chat_id"]:
                            found_ids.add(v)
                    try:
                        post = await req.post_data()
                    except Exception:
                        post = None
                    if post:
                        for m in TELEGRAM_TOKEN_RE.findall(post):
                            found_tokens.add(m)
                        for m in GENERIC_ID_RE.findall(post):
                            found_ids.add(m)
                        contexts.append({"type": "request_body_excerpt", "body": post[:1000]})
            except Exception:
                pass

        page.on("request", on_request)

        # Inject scripts to capture fetch/XHR bodies
        await page.add_init_script(
            f"""
            (function(){{
              const origFetch = window.fetch;
              window.fetch = async function(input, init) {{
                try {{
                  const dump = {{ url: (input && input.url) ? input.url : input, method: init && init.method ? init.method : 'GET', body: init && init.body ? init.body : null }};
                  console.log({json.dumps(CAPTURE_FETCH_PREFIX)} + JSON.stringify(dump));
                }} catch(e){{}}
                return origFetch.apply(this, arguments);
              }};
              const _open = XMLHttpRequest.prototype.open;
              const _send = XMLHttpRequest.prototype.send;
              XMLHttpRequest.prototype.open = function(method, url) {{
                this._cektokenid_url = url;
                return _open.apply(this, arguments);
              }};
              XMLHttpRequest.prototype.send = function(body) {{
                try {{
                  console.log({json.dumps(CAPTURE_XHR_PREFIX)} + JSON.stringify({{url: this._cektokenid_url, body: (typeof body === 'string') ? body : null}}));
                }} catch(e){{}}
                return _send.apply(this, arguments);
              }};
            }})();"""
        )

        # Go to the page
        try:
            await page.goto(url, wait_until="networkidle", timeout=timeout)
        except PWTimeout:
            try:
                await page.wait_for_load_state("domcontentloaded", timeout=5000)
            except Exception:
                pass
        except Exception as e:
            await browser.close()
            raise

        await page.wait_for_timeout(2500)

        content = await page.content()
        for t in TELEGRAM_TOKEN_RE.findall(content):
            found_tokens.add(t)
        for i in GENERIC_ID_RE.findall(content):
            found_ids.add(i)

        script_texts = await page.eval_on_selector_all("script", "els => els.map(e=>e.innerText).filter(Boolean).slice(0,100)")
        for script in script_texts:
            for t in TELEGRAM_TOKEN_RE.findall(script):
                found_tokens.add(t)
            for i in GENERIC_ID_RE.findall(script):
                found_ids.add(i)
            for bmatch in B64_RE.findall(script)[:15]:
                try:
                    b = bmatch
                    while len(b) % 4 != 0:
                        b += '='
                    decoded = base64.b64decode(b, validate=False)
                    try:
                        txt = decoded.decode("utf-8", errors="ignore")
                    except Exception:
                        txt = str(decoded)
                    for t in TELEGRAM_TOKEN_RE.findall(txt):
                        found_tokens.add(t)
                    for i in GENERIC_ID_RE.findall(txt):
                        found_ids.add(i)
                    contexts.append({"type":"decoded_script_excerpt", "excerpt": txt[:300]})
                except Exception:
                    pass

        await page.wait_for_timeout(1200)

        await browser.close()

    result = {
        "tokens": sorted(found_tokens),
        "likely_chat_ids": sorted(found_ids),
        "contexts": contexts[:30]
    }
    return result

def menu_web_scan():
    """Fungsi pembungkus untuk menjalankan scan web asinkron."""
    if not HAS_PLAYWRIGHT:
        print(f"\n{RED}[❌] Fitur ini membutuhkan Playwright. Silakan instal dulu: 'pip install playwright' dan 'python -m playwright install --with-deps'{ENDC}")
        return

    print(f"\n{GREEN}--- 🌐 Scan Web untuk Token/ID ---{ENDC}")
    print(f"{YELLOW}⚠️ PERINGATAN! Hanya jalankan pada situs yang Anda miliki atau memiliki izin eksplisit untuk diuji.{ENDC}")
    print(f"{GREEN}" + "-" * 60 + ENDC)

    target_url = input(f"Masukkan {BOLD}URL{ENDC} yang akan dipindai (Contoh: https://example.com): ")
    if not target_url or not target_url.startswith(('http://', 'https://')):
        print(f"{RED}[❌] URL tidak valid. Harus dimulai dengan http:// atau https://.{ENDC}")
        return

    try:
        print(f"\n[⏳] Memulai pemindaian URL: {target_url}...")
        res = asyncio.run(scan_url(target_url))
        pretty_print_scan_result(res)
    except Exception as e:
        print(f"{RED}\n[❌] ERROR saat memindai: {e}{ENDC}")
        print(f"{YELLOW}[ℹ️] Pastikan semua dependensi Playwright sudah terinstal.{ENDC}")
    print(f"{GREEN}" + "-" * 60 + ENDC)


# --- 7. Main Logic ---
def main():
    """Fungsi utama untuk menjalankan Mallz Tools."""
    os.system('cls' if os.name == 'nt' else 'clear')
    display_mallz_tools_logo()

    token = input(f"Masukkan {BOLD}Token Bot Telegram{ENDC} Anda (Kosongkan jika hanya ingin Web Scan): ").strip()

    bot_username = "N/A"
    is_token_valid = False

    if token:
        print("\n[⏳] Memvalidasi token...")
        me_res = call_api(token, "getMe")
        if not me_res.get("ok"):
            print(f"{RED}[❌] Validasi token gagal. {me_res.get('description', 'Token tidak valid.')}.{ENDC}")
            token = ""
        else:
            bot_username = me_res.get('result', {}).get('username', 'N/A')
            print(f"{GREEN}[✅] Token valid. Bot: @{bot_username}{ENDC}")
            is_token_valid = True

    while True:
        print(f"\n{GREEN}" + "=" * 60 + ENDC)
        status_token = f"{CYAN}@{bot_username}{ENDC}" if is_token_valid else f"{RED}{BOLD}[TOKEN KOSONG/TIDAK VALID]{ENDC}"
        print(f"{BOLD}MAIN MENU{ENDC} | Bot Aktif: {status_token}")
        print(f"{GREEN}" + "-" * 60 + ENDC)
        print(f"{CYAN}1.{ENDC} Cek Info & Status Token Bot")
        print(f"{CYAN}2.{ENDC} Kirim Pesan Massal (Butuh Token)")
        print(f"{CYAN}3.{ENDC} Ubah Info Bot (Nama, About, Bio - Butuh Token)")
        print(f"{CYAN}4.{ENDC} Ganti Token")
        print(f"{CYAN}5.{ENDC} {BOLD}Scan Web untuk Token/ID{ENDC} (Fitur Web Scan)")
        print(f"{CYAN}6.{ENDC} Keluar")
        print(f"{GREEN}" + "-" * 60 + ENDC)

        pilihan = input(f"Masukkan pilihan ({CYAN}1-6{ENDC}): ")

        if pilihan in ('1', '2', '3') and not token:
            print(f"{YELLOW}[⚠️] Fitur ini membutuhkan Token Bot. Harap masukkan Token Bot terlebih dahulu di menu 4.{ENDC}")
            time.sleep(1)
        elif pilihan == '1':
            cek_token_info(token)
        elif pilihan == '2':
            kirim_pesan_massal(token)
        elif pilihan == '3':
            ubah_info_bot(token)
        elif pilihan == '4':
            print("\n[🔄] Mengganti token...")
            os.system('cls' if os.name == 'nt' else 'clear')
            main()
            return
        elif pilihan == '5':
            menu_web_scan()
        elif pilihan == '6':
            print(f"\n{GREEN}[👋] Terima kasih telah menggunakan Mallz Tools. Sampai jumpa!{ENDC}")
            break
        else:
            print(f"{RED}\n[❌] Pilihan tidak valid. Silakan coba lagi.{ENDC}")
            time.sleep(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n{YELLOW}[👋] Operasi dihentikan oleh pengguna. Keluar.{ENDC}")
        sys.exit(0)
