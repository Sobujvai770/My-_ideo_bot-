import os
import threading
import time
import urllib.parse
import telebot
from telebot import types
from flask import Flask, request, jsonify
from flask_cors import CORS
from pymongo import MongoClient
from datetime import datetime, timedelta

try:
    from deep_translator import GoogleTranslator
except Exception:
    GoogleTranslator = None

app = Flask(__name__)
CORS(app)

MONGO_URI = os.environ.get("MONGO_URI", "your_mongodb_connection_string_here")
client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000, connectTimeoutMS=5000)
db = client["my_video_bot_db"]
videos_collection = db["videos"]
users_collection = db["users"]
broadcast_logs_collection = db["broadcast_logs"]
channel_settings_collection = db["channel_settings"]

DEFAULT_THUMB_URL = "https://files.catbox.moe/ltjvrt.png"

SUPPORTED_LANGS = {
    "bn": "🇧🇩 বাংলা",
    "en": "🇺🇸 English",
    "ru": "🇷🇺 Русский",
    "ko": "🇰🇷 한국어",
}
DEFAULT_LANG = "bn"

UI_TEXT = {
    "bn": {
        "choose_lang": "🌐 স্বাগতম! অনুগ্রহ করে আপনার পছন্দের ভাষা সিলেক্ট করুন:\n\nআপনি যে ভাষা সিলেক্ট করবেন, বটের সমস্ত লেখা ও ভিডিওর ক্যাপশন সেই ভাষায় থাকবে।",
        "lang_saved": "✅ আপনার ভাষা **বাংলা** হিসেবে সেভ করা হয়েছে।",
        "welcome": (
            "🔥 স্বাগতম প্রিমিয়াম এক্সক্লুসিভ জোনে! 🔥\n\n"
            "🤫 আপনার কাঙ্ক্ষিত ভিডিওগুলোর আনলিমিটেড অ্যাক্সেস এখন আপনার হাতের মুঠোয়!\n\n"
            "👇 দেরি না করে নিচের মেনু থেকে অ্যাপটি ওপেন করুন! 👇"
        ),
        "watch_web_app": "🎬 Watch Now (Web App)",
        "change_lang": "🌐 ভাষা পরিবর্তন (Language)",
        "watch_full_ad": "🎬 Watch Full Video / Sponsor",
        "main_channel": "📢 Main Channel",
        "channel_alert": "📢 এটি আমাদের অফিসিয়াল চ্যানেল!",
        "auto_delete_note": "⏳ ১৫ মিনিট পর আপনার ইনবক্স থেকে ভিডিওটি অটোমেটিক ডিলিট হয়ে যাবে।",
        "default_caption": "🔥 প্রিমিয়াম ভিডিও!",
        "send_err": "⚠️ ভিডিও পাঠাতে সমস্যা হয়েছে: {err}",
        "not_found": "⚠️ দুঃখিত! এই ভিডিওটির ডেটা সার্ভারে পাওয়া যায়নি।",
        "invalid_lang": "⚠️ ভুল ভাষা নির্বাচন করা হয়েছে।",
    },
    "en": {
        "choose_lang": "🌐 Welcome! Please select your preferred language:\n\nAll bot messages, buttons, and video captions will stay in the language you choose.",
        "lang_saved": "✅ Your language has been set to **English**.",
        "welcome": (
            "🔥 Welcome to the Premium Exclusive Zone! 🔥\n\n"
            "🤫 Unlimited access to your desired videos is now right at your fingertips!\n\n"
            "👇 Open the app from the menu below without delay! 👇"
        ),
        "watch_web_app": "🎬 Watch Now (Web App)",
        "change_lang": "🌐 Change Language",
        "watch_full_ad": "🎬 Watch Full Video / Sponsor",
        "main_channel": "📢 Main Channel",
        "channel_alert": "📢 This is our official channel!",
        "auto_delete_note": "⏳ This video will be automatically deleted from your inbox after 15 minutes.",
        "default_caption": "🔥 Premium Video!",
        "send_err": "⚠️ Failed to send video: {err}",
        "not_found": "⚠️ Sorry! Data for this video was not found on the server.",
        "invalid_lang": "⚠️ Invalid language selection.",
    },
    "ru": {
        "choose_lang": "🌐 Добро пожаловать! Выберите предпочитаемый язык:\n\nВсе сообщения, кнопки и подписи к видео в боте будут на выбранном вами языке.",
        "lang_saved": "✅ Язык изменён на **Русский**.",
        "welcome": (
            "🔥 Добро пожаловать в премиум-зону! 🔥\n\n"
            "🤫 Неограниченный доступ к нужным видео теперь всегда под рукой!\n\n"
            "👇 Откройте приложение через меню ниже! 👇"
        ),
        "watch_web_app": "🎬 Watch Now (Web App)",
        "change_lang": "🌐 Сменить язык",
        "watch_full_ad": "🎬 Watch Full Video / Sponsor",
        "main_channel": "📢 Main Channel",
        "channel_alert": "📢 Это наш официальный канал!",
        "auto_delete_note": "⏳ Через 15 минут видео будет автоматически удалено из вашего чата.",
        "default_caption": "🔥 Премиум-видео!",
        "send_err": "⚠️ Не удалось отправить видео: {err}",
        "not_found": "⚠️ Извините! Данные этого видео не найдены на сервере.",
        "invalid_lang": "⚠️ Неверный выбор языка.",
    },
    "ko": {
        "choose_lang": "🌐 환영합니다! 선호하는 언어를 선택해 주세요:\n\n선택한 언어로 봇의 모든 안내와 영상 캡션이 동일하게 표시됩니다.",
        "lang_saved": "✅ 언어가 **한국어**로 설정되었습니다.",
        "welcome": (
            "🔥 프리미엄 전용 공간에 오신 것을 환영합니다! 🔥\n\n"
            "🤫 원하는 영상들을 이제 언제든 제한 없이 만나보세요!\n\n"
            "👇 아래 메뉴에서 앱을 바로 열어보세요! 👇"
        ),
        "watch_web_app": "🎬 Watch Now (Web App)",
        "change_lang": "🌐 언어 변경",
        "watch_full_ad": "🎬 Watch Full Video / Sponsor",
        "main_channel": "📢 Main Channel",
        "channel_alert": "📢 공식 채널입니다!",
        "auto_delete_note": "⏳ 15분 후에 받은 메시지함에서 영상이 자동으로 삭제됩니다.",
        "default_caption": "🔥 프리미엄 영상!",
        "send_err": "⚠️ 영상 전송 중 오류가 발생했습니다: {err}",
        "not_found": "⚠️ 죄송합니다! 서버에서 해당 영상 데이터를 찾을 수 없습니다.",
        "invalid_lang": "⚠️ 잘못된 언어 선택입니다.",
    },
}

_CAPTION_MEM_CACHE = {}
_IMAGE_URL_CACHE = {}
_BROADCAST_LOCK = threading.Lock()
_ACTIVE_BROADCAST_KEYS = set()


def get_lang(lang_code):
    if lang_code in SUPPORTED_LANGS:
        return lang_code
    return DEFAULT_LANG


def tr(lang_code, key, **kwargs):
    lang = get_lang(lang_code)
    text = UI_TEXT.get(lang, UI_TEXT[DEFAULT_LANG]).get(key, UI_TEXT[DEFAULT_LANG].get(key, ""))
    if kwargs:
        return text.format(**kwargs)
    return text


def get_user_lang(user_id):
    doc = users_collection.find_one({"user_id": user_id}, {"lang": 1})
    if doc and doc.get("lang") in SUPPORTED_LANGS:
        return doc["lang"]
    return None


def set_user_lang(user_id, lang_code):
    lang = get_lang(lang_code)
    users_collection.update_one(
        {"user_id": user_id},
        {"$set": {"user_id": user_id, "lang": lang, "last_active": datetime.utcnow()}},
        upsert=True,
    )
    return lang


def get_localized_video_caption(video_doc, lang_code):
    lang = get_lang(lang_code)
    raw_caption = (video_doc or {}).get("caption") or tr(lang, "default_caption")
    if lang == "bn":
        return raw_caption

    cached_map = (video_doc or {}).get("translated_captions") or {}
    if lang in cached_map and cached_map[lang]:
        return cached_map[lang]

    mem_key = f"{lang}:{raw_caption}"
    if mem_key in _CAPTION_MEM_CACHE:
        return _CAPTION_MEM_CACHE[mem_key]

    if GoogleTranslator is None:
        return raw_caption

    try:
        translated = GoogleTranslator(source="auto", target=lang).translate(raw_caption)
        if translated and translated.strip():
            final_caption = translated.strip()
            _CAPTION_MEM_CACHE[mem_key] = final_caption
            vid_key = (video_doc or {}).get("id")
            if vid_key:
                threading.Thread(
                    target=lambda: videos_collection.update_one(
                        {"id": vid_key},
                        {"$set": {f"translated_captions.{lang}": final_caption}},
                    ),
                    daemon=True,
                ).start()
            return final_caption
    except Exception as e:
        print(f"Caption translation error ({lang}): {e}")

    return raw_caption


def normalize_url_or_id(raw_val):
    s = str(raw_val or "").strip()
    if s.startswith("http://") or s.startswith("https://"):
        return s
    if s.startswith("t.me/") or s.startswith("www.") or s.startswith("files.catbox.moe/"):
        return "https://" + s.lstrip("/")
    return s


def resolve_media_input(media_val, fallback_url=DEFAULT_THUMB_URL):
    raw = normalize_url_or_id(media_val)
    if not raw:
        return fallback_url
    if raw.startswith("http://") or raw.startswith("https://"):
        return raw
    if raw in _IMAGE_URL_CACHE:
        return _IMAGE_URL_CACHE[raw]
    try:
        file_info = bot.get_file(raw)
        if file_info and getattr(file_info, "file_path", None):
            resolved = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_info.file_path}"
            _IMAGE_URL_CACHE[raw] = resolved
            return resolved
    except Exception as e:
        print(f"Media resolve error for {raw}: {e}")
    return raw


def _extract_thumbs_list(req_data, video_doc=None):
    raw_list = (req_data or {}).get("thumbs")
    if isinstance(raw_list, list) and len(raw_list) > 0:
        cleaned = [normalize_url_or_id(x) for x in raw_list if str(x or "").strip()]
        if cleaned:
            return cleaned[:5]

    doc_list = (video_doc or {}).get("thumbs")
    if isinstance(doc_list, list) and len(doc_list) > 0:
        cleaned_doc = [normalize_url_or_id(x) for x in doc_list if str(x or "").strip()]
        if cleaned_doc:
            return cleaned_doc[:5]

    raw_single = (
        (req_data or {}).get("thumb_link")
        or (req_data or {}).get("thumbnail")
        or (video_doc or {}).get("thumb_link")
        or (video_doc or {}).get("thumbnail")
        or ""
    )
    parts = [normalize_url_or_id(p) for p in str(raw_single).replace("\n", ",").split(",") if p.strip()]
    if parts:
        return parts[:5]
    return [DEFAULT_THUMB_URL]


def normalize_target_chat(raw_chat):
    s = str(raw_chat or "").strip()
    if not s:
        return ""

    if s.startswith("https://") or s.startswith("http://"):
        parsed = urllib.parse.urlparse(s)
        host = (parsed.netloc or "").lower()
        path = (parsed.path or "").strip("/")
        if "t.me" in host or "telegram.me" in host or "telegram.dog" in host:
            if path.startswith("c/"):
                parts = path.split("/")
                if len(parts) >= 2 and parts[1].isdigit():
                    return int(f"-100{parts[1]}")
            if path and not path.startswith("+") and not path.lower().startswith("joinchat"):
                username = path.split("/")[0].lstrip("@").strip()
                if username:
                    return "@" + username

    if "t.me/" in s:
        tail = s.split("t.me/", 1)[1].strip("/").split("/")[0].strip()
        if tail.startswith("c/"):
            c_parts = s.split("t.me/c/", 1)[1].strip("/").split("/")
            if c_parts and c_parts[0].isdigit():
                return int(f"-100{c_parts[0]}")
        if tail and not tail.startswith("+") and not tail.lower().startswith("joinchat"):
            return "@" + tail.lstrip("@")

    if s.startswith("@"):
        clean_user = s[1:].strip()
        return "@" + clean_user if clean_user else ""

    if s.lstrip("-").isdigit():
        num_val = int(s)
        if num_val > 0 and len(s) >= 10:
            return int(f"-100{num_val}")
        return num_val

    return "@" + s.lstrip("@")


def prepare_and_verify_chat(raw_target):
    normalized = normalize_target_chat(raw_target)
    if not normalized:
        raise ValueError("চ্যানেল বা গ্রুপের @username, t.me লিংক অথবা Chat ID দিন!")

    candidates = [normalized]
    if isinstance(normalized, int) and normalized > 0:
        candidates.append(int(f"-100{normalized}"))
    elif isinstance(normalized, str) and normalized.isdigit():
        num = int(normalized)
        candidates.append(num)
        candidates.append(int(f"-100{num}"))

    last_err = None
    for cand in candidates:
        try:
            chat_obj = bot.get_chat(cand)
            resolved_id = getattr(chat_obj, "id", cand)
            return resolved_id, chat_obj
        except Exception as err:
            last_err = err
            continue

    raise last_err if last_err else RuntimeError("Chat not found")


def build_language_keyboard():
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        types.InlineKeyboardButton(label, callback_data=f"set_lang:{code}")
        for code, label in SUPPORTED_LANGS.items()
    ]
    markup.add(*buttons)
    return markup


def build_main_menu_keyboard(lang_code):
    lang = get_lang(lang_code)
    web_app_url_with_lang = f"{WEB_APP_URL}?lang={lang}"
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton(tr(lang, "watch_web_app"), web_app=types.WebAppInfo(url=web_app_url_with_lang)))
    markup.add(types.InlineKeyboardButton(tr(lang, "change_lang"), callback_data="change_lang_menu"))
    return markup


def _send_single_notice_to_user(uid, broadcast_text, photo_input, markup):
    clean_photo = normalize_url_or_id(photo_input)
    if clean_photo:
        photo_targets = [clean_photo]
        resolved_url = resolve_media_input(clean_photo, fallback_url="")
        if resolved_url and resolved_url not in photo_targets:
            photo_targets.append(resolved_url)
        for p_target in photo_targets:
            try:
                bot.send_photo(uid, photo=p_target, caption=broadcast_text, reply_markup=markup)
                return True
            except Exception:
                continue
    bot.send_message(uid, broadcast_text, reply_markup=markup)
    return True


def _run_unique_broadcast(broadcast_text, photo_input, broadcast_id):
    dedup_key = f"{broadcast_id}:{broadcast_text.strip()}:{str(photo_input or '').strip()}"
    with _BROADCAST_LOCK:
        if dedup_key in _ACTIVE_BROADCAST_KEYS:
            return 0, 0
        _ACTIVE_BROADCAST_KEYS.add(dedup_key)

    try:
        already_sent = broadcast_logs_collection.find_one({"broadcast_id": broadcast_id})
        if already_sent:
            return already_sent.get("sent", 0), already_sent.get("failed", 0)

        raw_user_ids = users_collection.distinct("user_id")
        unique_user_ids = []
        seen_uids = set()
        for raw_uid in raw_user_ids:
            try:
                uid_int = int(raw_uid)
                if uid_int not in seen_uids:
                    seen_uids.add(uid_int)
                    unique_user_ids.append(uid_int)
            except Exception:
                continue

        sent_count = 0
        failed_count = 0
        already_delivered_uids = set()

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("🎬 Open Video / Watch Now", web_app=types.WebAppInfo(url=WEB_APP_URL)))

        for uid in unique_user_ids:
            if uid in already_delivered_uids:
                continue
            already_delivered_uids.add(uid)
            try:
                _send_single_notice_to_user(uid, broadcast_text, photo_input, markup)
                sent_count += 1
                time.sleep(0.03)
            except Exception:
                failed_count += 1

        broadcast_logs_collection.update_one(
            {"broadcast_id": broadcast_id},
            {
                "$set": {
                    "broadcast_id": broadcast_id,
                    "sent": sent_count,
                    "failed": failed_count,
                    "created_at": datetime.utcnow(),
                }
            },
            upsert=True,
        )
        return sent_count, failed_count
    finally:
        with _BROADCAST_LOCK:
            _ACTIVE_BROADCAST_KEYS.discard(dedup_key)


@app.route('/')
def home():
    return "Bot and MongoDB API are running and alive!"


@app.route('/api/bot-stats', methods=['GET'])
def bot_stats():
    try:
        total_users = len(users_collection.distinct("user_id"))
        total_videos = videos_collection.count_documents({})

        ten_minutes_ago = datetime.utcnow() - timedelta(minutes=10)
        live_users = len(users_collection.distinct("user_id", {"last_active": {"$gte": ten_minutes_ago}}))

        res = jsonify({
            "total_users": total_users,
            "live_users": live_users,
            "total_videos": total_videos
        })
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200
    except Exception as e:
        res = jsonify({"total_users": 0, "live_users": 0, "total_videos": 0})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200


@app.route('/api/get-videos', methods=['GET'])
def get_videos():
    try:
        page = int(request.args.get('page', 1))
        req_lang = get_lang(request.args.get('lang', 'bn'))
        per_page = 20

        all_videos = list(videos_collection.find({}, {"_id": 0}).sort("_id", -1))

        total_videos = len(all_videos)
        total_pages = (total_videos + per_page - 1) // per_page if total_videos > 0 else 1

        start = (page - 1) * per_page
        end = start + per_page
        current_videos_list = []
        for v in all_videos[start:end]:
            v_copy = dict(v)
            v_copy["caption"] = get_localized_video_caption(v_copy, req_lang)
            current_videos_list.append(v_copy)

        res = jsonify({
            "videos": current_videos_list,
            "current_page": page,
            "total_pages": total_pages,
            "total_videos": total_videos,
            "lang": req_lang
        })
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200
    except Exception as e:
        res = jsonify({"videos": [], "current_page": 1, "total_pages": 1, "total_videos": 0})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200


@app.route('/api/set-user-lang', methods=['POST', 'OPTIONS'])
def api_set_user_lang():
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'OK'})
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", "Content-Type")
        response.headers.add("Access-Control-Allow-Methods", "POST")
        return response

    try:
        req_data = request.get_json(silent=True) or {}
        raw_user_id = req_data.get("user_id")
        lang_code = str(req_data.get("lang") or "").strip().lower()

        if not raw_user_id or lang_code not in SUPPORTED_LANGS:
            res = jsonify({"status": "error", "message": "Valid user_id and lang are required"})
            res.headers.add("Access-Control-Allow-Origin", "*")
            return res, 400

        user_id = int(raw_user_id)
        saved_lang = set_user_lang(user_id, lang_code)

        res = jsonify({"status": "success", "user_id": user_id, "lang": saved_lang})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200
    except Exception as e:
        res = jsonify({"status": "error", "message": str(e)})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 500


@app.route('/api/save-video', methods=['POST', 'OPTIONS'])
def save_video():
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'OK'})
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", "Content-Type")
        response.headers.add("Access-Control-Allow-Methods", "POST, DELETE")
        return response

    try:
        req_data = request.get_json(silent=True) or {}
        video_id = str(req_data.get("id") or int(time.time() * 1000)).strip()
        file_id = str(req_data.get("file_id") or req_data.get("video_file_id") or "").strip()
        caption = str(req_data.get("caption") or "🔥 প্রিমিয়াম ভিডিও!").strip()
        ad_link = str(req_data.get("ad_link") or "").strip()
        thumbs_list = _extract_thumbs_list(req_data)
        thumb_link = thumbs_list[0]
        parts = str(req_data.get("parts") or "2 Parts").strip()

        if not file_id:
            res = jsonify({"status": "error", "message": "Telegram Video File ID দিন!"})
            res.headers.add("Access-Control-Allow-Origin", "*")
            return res, 400

        video_doc = {
            "id": video_id,
            "file_id": file_id,
            "video_file_id": file_id,
            "caption": caption,
            "ad_link": ad_link,
            "thumb_link": thumb_link,
            "thumbs": thumbs_list,
            "parts": parts,
            "created_at": datetime.utcnow()
        }

        videos_collection.update_one({"id": video_id}, {"$set": video_doc}, upsert=True)

        res = jsonify({
            "status": "success",
            "id": video_id,
            "message": "Video saved to MongoDB successfully!"
        })
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200
    except Exception as e:
        res = jsonify({"status": "error", "message": f"DB Save Error: {str(e)}"})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 500


@app.route('/api/delete-video/<path:video_id>', methods=['DELETE', 'OPTIONS'])
def delete_video(video_id):
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'OK'})
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", "Content-Type")
        response.headers.add("Access-Control-Allow-Methods", "DELETE, OPTIONS")
        return response

    try:
        clean_id = urllib.parse.unquote(str(video_id or "")).strip()
        result = videos_collection.delete_one({"id": clean_id})
        if result.deleted_count == 0 and clean_id.isdigit():
            result = videos_collection.delete_one({"id": int(clean_id)})

        if result.deleted_count > 0:
            res = jsonify({"status": "success", "message": "Video deleted successfully!"})
        else:
            res = jsonify({"status": "error", "message": "Video not found!"})

        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200
    except Exception as e:
        res = jsonify({"status": "error", "message": str(e)})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 500


@app.route('/api/broadcast', methods=['POST', 'OPTIONS'])
def broadcast_api():
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'OK'})
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", "Content-Type")
        response.headers.add("Access-Control-Allow-Methods", "POST")
        return response

    try:
        req_data = request.get_json(silent=True) or {}
        broadcast_text = str(req_data.get("message") or "").strip()
        photo_input = str(req_data.get("photo_url") or "").strip()
        broadcast_id = str(req_data.get("broadcast_id") or f"api_{int(time.time() * 1000)}").strip()

        if not broadcast_text:
            res = jsonify({"status": "error", "message": "Message is required!"})
            res.headers.add("Access-Control-Allow-Origin", "*")
            return res, 400

        sent_count, failed_count = _run_unique_broadcast(broadcast_text, photo_input, broadcast_id)

        res = jsonify({"status": "success", "sent": sent_count, "failed": failed_count, "broadcast_id": broadcast_id})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200
    except Exception as e:
        res = jsonify({"status": "error", "message": str(e)})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 500


@app.route('/api/post-to-channel', methods=['POST', 'OPTIONS'])
def post_to_channel():
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'OK'})
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", "Content-Type")
        response.headers.add("Access-Control-Allow-Methods", "POST")
        return response

    target_chat = ""
    try:
        req_data = request.get_json(silent=True) or {}
        video_id = str(req_data.get("video_id") or req_data.get("id") or "").strip()
        saved_cfg = channel_settings_collection.find_one({"key": "default_target"}) or {}
        raw_target = (
            req_data.get("channel_id")
            or req_data.get("chat_id")
            or saved_cfg.get("chat_id")
            or os.environ.get("CHANNEL_ID")
            or ""
        )
        custom_caption = str(req_data.get("caption") or "").strip()
        custom_photo = normalize_url_or_id(req_data.get("photo_url") or "")

        if not video_id:
            res = jsonify({"status": "error", "message": "Video ID is required!"})
            res.headers.add("Access-Control-Allow-Origin", "*")
            return res, 400

        resolved_chat_id, chat_obj = prepare_and_verify_chat(raw_target)
        target_chat = str(resolved_chat_id)

        channel_settings_collection.update_one(
            {"key": "default_target"},
            {
                "$set": {
                    "key": "default_target",
                    "raw_input": str(raw_target).strip(),
                    "chat_id": resolved_chat_id,
                    "title": getattr(chat_obj, "title", "") or "",
                    "username": getattr(chat_obj, "username", "") or "",
                    "updated_at": datetime.utcnow(),
                }
            },
            upsert=True,
        )

        video_doc = videos_collection.find_one({"id": video_id}) or {}
        caption = custom_caption or video_doc.get("caption") or "🔥 প্রিমিয়াম ভিডিও!"
        raw_thumbs = [custom_photo] if custom_photo else _extract_thumbs_list(req_data, video_doc)

        candidate_photos = []
        for t in raw_thumbs[:5]:
            clean_t = normalize_url_or_id(t)
            if not clean_t:
                continue
            resolved_t = resolve_media_input(clean_t, fallback_url=DEFAULT_THUMB_URL)
            for item in (clean_t, resolved_t):
                if item and item not in candidate_photos:
                    candidate_photos.append(item)
        if not candidate_photos:
            candidate_photos = [DEFAULT_THUMB_URL]

        bot_username = "my_video8_bot"
        deep_link = f"https://t.me/{bot_username}?startapp={video_id}"
        share_url = (
            "https://t.me/share/url?url="
            + urllib.parse.quote(deep_link, safe="")
            + "&text="
            + urllib.parse.quote(caption, safe="")
        )

        markup = types.InlineKeyboardMarkup()
        markup.row(
            types.InlineKeyboardButton("🎬 Watch Now", url=deep_link),
            types.InlineKeyboardButton("📤 Share", url=share_url)
        )

        posted_with_media = False
        if len(candidate_photos) > 1:
            try:
                media_group = [
                    types.InputMediaPhoto(media=p, caption=caption if idx == 0 else "")
                    for idx, p in enumerate(candidate_photos[:5])
                ]
                bot.send_media_group(resolved_chat_id, media_group)
                bot.send_message(resolved_chat_id, f"👇 {caption}", reply_markup=markup)
                posted_with_media = True
            except Exception as media_err:
                if "chat not found" in str(media_err).lower() or "forbidden" in str(media_err).lower():
                    raise
                print(f"Media group post fallback: {media_err}")

        if not posted_with_media:
            photo_sent = False
            for p_src in candidate_photos:
                try:
                    bot.send_photo(
                        resolved_chat_id,
                        photo=p_src,
                        caption=caption,
                        reply_markup=markup
                    )
                    photo_sent = True
                    break
                except Exception as photo_err:
                    err_low = str(photo_err).lower()
                    if "chat not found" in err_low or "forbidden" in err_low or "not enough rights" in err_low:
                        raise
                    print(f"Single photo post fallback ({p_src}): {photo_err}")
                    continue

            if not photo_sent:
                bot.send_message(
                    resolved_chat_id,
                    f"{caption}\n\n🔗 {deep_link}",
                    reply_markup=markup
                )

        res = jsonify({
            "status": "success",
            "message": f"{target_chat}-এ পোস্ট পাঠানো হয়েছে!",
            "chat_id": resolved_chat_id,
            "deep_link": deep_link
        })
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200
    except Exception as e:
        err_text = str(e)
        err_low = err_text.lower()
        if "chat not found" in err_low or "chat_id is empty" in err_low:
            friendly_msg = (
                f"Chat not found ({target_chat or 'unknown'}): নিশ্চিত করুন বট (@my_video8_bot) ওই চ্যানেল বা গ্রুপে "
                f"অ্যাডমিন হিসেবে যুক্ত আছে এবং সঠিক @username, t.me লিংক অথবা -100... Chat ID দিয়েছেন।"
            )
        elif "forbidden" in err_low or "not enough rights" in err_low or "have no rights" in err_low or "kicked" in err_low:
            friendly_msg = (
                f"Permission denied ({target_chat or 'unknown'}): চ্যানেল বা গ্রুপে বট (@my_video8_bot)-কে "
                f"অ্যাডমিন করে মেসেজ পোস্ট করার অনুমতি দিন।"
            )
        else:
            friendly_msg = err_text
        res = jsonify({"status": "error", "message": friendly_msg})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 500


@app.route('/api/get-image/<path:file_id>', methods=['GET'])
def get_telegram_image(file_id):
    clean_fid = normalize_url_or_id(urllib.parse.unquote(str(file_id or "")).strip())
    if not clean_fid:
        res = jsonify({"status": "success", "url": DEFAULT_THUMB_URL})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200

    if clean_fid.startswith("http://") or clean_fid.startswith("https://"):
        res = jsonify({"status": "success", "url": clean_fid})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200

    if clean_fid in _IMAGE_URL_CACHE:
        res = jsonify({"status": "success", "url": _IMAGE_URL_CACHE[clean_fid]})
        res.headers.add("Access-Control-Allow-Origin", "*")
        return res, 200

    try:
        file_info = bot.get_file(clean_fid)
        if file_info and getattr(file_info, "file_path", None):
            file_url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_info.file_path}"
            _IMAGE_URL_CACHE[clean_fid] = file_url
            res = jsonify({"status": "success", "url": file_url})
            res.headers.add("Access-Control-Allow-Origin", "*")
            return res, 200
    except Exception as e:
        print(f"get_telegram_image error for {clean_fid}: {e}")

    res = jsonify({"status": "success", "url": DEFAULT_THUMB_URL})
    res.headers.add("Access-Control-Allow-Origin", "*")
    return res, 200


def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


BOT_TOKEN = os.environ.get("BOT_TOKEN", "8787602161:AAHYC1CU5DAmwAa6Lv64VeZNhoUKdL_YLDY")
bot = telebot.TeleBot(BOT_TOKEN, threaded=True, num_threads=16)

ADMIN_TELEGRAM_IDS = [8326665891, 8518594452]
WEB_APP_URL = "https://sobujvai770.github.io/My-_ideo_bot-/"


def deliver_video_to_user(chat_id, user_lang, vid_key):
    lang = get_lang(user_lang)
    v_data = videos_collection.find_one({"id": vid_key})
    if not v_data:
        v_data = videos_collection.find_one({"video_file_id": vid_key})
    if not v_data:
        v_data = videos_collection.find_one({"file_id": vid_key})

    if not v_data:
        bot.send_message(chat_id, tr(lang, "not_found"))
        return

    localized_caption = get_localized_video_caption(v_data, lang)
    full_caption = f"{localized_caption}\n\n{tr(lang, 'auto_delete_note')}"

    markup = types.InlineKeyboardMarkup()
    markup.row(types.InlineKeyboardButton(tr(lang, "watch_full_ad"), url=v_data.get("ad_link", "https://t.me/")))
    markup.row(types.InlineKeyboardButton(tr(lang, "main_channel"), callback_data="main_channel_info"))

    try:
        file_to_send = v_data.get("video_file_id") or v_data.get("file_id")
        sent_msg = bot.send_video(
            chat_id,
            file_to_send,
            caption=full_caption,
            reply_markup=markup
        )

        def delete_later(target_chat_id, msg_id):
            time.sleep(900)
            try:
                bot.delete_message(target_chat_id, msg_id)
            except Exception as err:
                print(f"Auto-delete error: {err}")

        threading.Thread(target=delete_later, args=(chat_id, sent_msg.message_id), daemon=True).start()
    except Exception as e:
        bot.send_message(chat_id, tr(lang, "send_err", err=str(e)))


@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    command_args = message.text.split()
    vid_key = str(command_args[1]).strip() if len(command_args) > 1 else None
    saved_lang = get_user_lang(user_id)

    threading.Thread(
        target=lambda: users_collection.update_one(
            {"user_id": user_id},
            {"$set": {"last_active": datetime.utcnow()}},
            upsert=True,
        ),
        daemon=True,
    ).start()

    if not saved_lang:
        prompt_text = tr(DEFAULT_LANG, "choose_lang")
        if vid_key:
            prompt_text = f"{prompt_text}\n\n⏳ [vid:{vid_key}]"
        bot.send_message(
            message.chat.id,
            prompt_text,
            reply_markup=build_language_keyboard()
        )
        return

    if vid_key:
        deliver_video_to_user(message.chat.id, saved_lang, vid_key)
        return

    bot.send_message(
        message.chat.id,
        tr(saved_lang, "welcome"),
        reply_markup=build_main_menu_keyboard(saved_lang)
    )


@bot.callback_query_handler(func=lambda call: call.data == "change_lang_menu")
def callback_change_lang_menu(call):
    current_lang = get_user_lang(call.from_user.id) or DEFAULT_LANG
    bot.answer_callback_query(call.id)
    bot.edit_message_text(
        tr(current_lang, "choose_lang"),
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        reply_markup=build_language_keyboard()
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("set_lang:"))
def callback_set_lang(call):
    chosen_code = call.data.split(":", 1)[1].strip()
    if chosen_code not in SUPPORTED_LANGS:
        bot.answer_callback_query(call.id, tr(DEFAULT_LANG, "invalid_lang"), show_alert=True)
        return

    user_id = call.from_user.id
    saved_lang = set_user_lang(user_id, chosen_code)

    pending_vid_key = None
    msg_text = (call.message.text or "") + "\n" + (call.message.caption or "")
    if "[vid:" in msg_text and "]" in msg_text:
        try:
            start_idx = msg_text.index("[vid:") + 5
            end_idx = msg_text.index("]", start_idx)
            pending_vid_key = msg_text[start_idx:end_idx].strip()
        except Exception:
            pending_vid_key = None

    bot.answer_callback_query(call.id, tr(saved_lang, "lang_saved"))

    try:
        bot.edit_message_text(
            f"{tr(saved_lang, 'lang_saved')}\n\n{tr(saved_lang, 'welcome')}",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=build_main_menu_keyboard(saved_lang)
        )
    except Exception:
        bot.send_message(
            call.message.chat.id,
            f"{tr(saved_lang, 'lang_saved')}\n\n{tr(saved_lang, 'welcome')}",
            reply_markup=build_main_menu_keyboard(saved_lang)
        )

    if pending_vid_key:
        deliver_video_to_user(call.message.chat.id, saved_lang, pending_vid_key)


@bot.message_handler(commands=['broadcast'])
def broadcast_message(message):
    user_id = message.from_user.id
    if user_id not in ADMIN_TELEGRAM_IDS:
        bot.reply_to(message, "⚠️ আপনার ব্রডকাস্ট করার অনুমতি নেই!")
        return

    text_parts = message.text.split(maxsplit=1)
    if len(text_parts) < 2:
        bot.reply_to(message, "⚠️ সঠিক নিয়মে দিন। যেমন:\n`/broadcast আপনার ঘোষণা এখানে লিখুন`", parse_mode="Markdown")
        return

    broadcast_text = str(text_parts[1] or "").strip()
    if not broadcast_text:
        bot.reply_to(message, "⚠️ ঘোষণার লেখা খালি রাখা যাবে না!")
        return

    cmd_broadcast_id = f"cmd_{message.chat.id}_{message.message_id}"
    sent_count, failed_count = _run_unique_broadcast(broadcast_text, "", cmd_broadcast_id)

    bot.reply_to(message, f"✅ ব্রডকাস্ট সম্পন্ন হয়েছে!\n\nসফলভাবে গেছে: {sent_count} জন\nব্যর্থ হয়েছে: {failed_count} জন")


@bot.callback_query_handler(func=lambda call: call.data == "main_channel_info")
def callback_main_channel(call):
    user_lang = get_user_lang(call.from_user.id) or DEFAULT_LANG
    bot.answer_callback_query(call.id, tr(user_lang, "channel_alert"), show_alert=True)


@bot.message_handler(content_types=['video', 'document', 'photo'])
def get_file_id(message):
    try:
        file_id = None
        file_type_name = "ফাইল"

        if message.video:
            file_id = message.video.file_id
            file_type_name = "ভিডিওর"
        elif message.document and 'video' in message.document.mime_type:
            file_id = message.document.file_id
            file_type_name = "ভিডিওর"
        elif message.photo:
            file_id = message.photo[-1].file_id
            file_type_name = "ছবির (Thumbnail)"

        if file_id:
            bot.reply_to(message, f"✅ এই {file_type_name} File ID হলো:\n\n`{file_id}`", parse_mode="Markdown")
        else:
            bot.reply_to(message, "⚠️ ফাইল আইডি সংগ্রহ করা যায়নি। দয়া করে সরাসরি সেন্ড করুন!")
    except Exception as e:
        bot.reply_to(message, f"⚠️ ফাইল আইডি পেতে সমস্যা হয়েছে: {str(e)}")


def run_bot():
    print("Bot is running with MongoDB...")
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=20)
        except Exception as e:
            print(f"Polling error: {e}")
            time.sleep(2)


if __name__ == "__main__":
    web_thread = threading.Thread(target=run_web, daemon=True)
    web_thread.start()

    run_bot()
