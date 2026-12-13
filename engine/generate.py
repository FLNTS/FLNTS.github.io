"""Генератор памяток. Запускается в GitHub Actions (за рубежом, OpenAI доступен).
Вход: JOB_ID — номер задания; само задание забирается у студии (STUDIO_URL) по секрету ENGINE_SECRET.
Выход: результат отправляется обратно в студию + уведомление автору в Telegram.
Только стандартная библиотека — без pip install, чтобы запуск был быстрым."""
import base64
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def http(method, url, data=None, headers=None, timeout=300):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def read(name):
    with open(os.path.join(HERE, "skill", name), encoding="utf-8") as f:
        return f.read()


BASE = """Ты делаешь живые короткие памятки по мобильной игре Tiles Survive для сайта альянса.
Вход — проверенный автором текст (бывшая надиктовка опытного игрока) и его скриншоты.

ЖЁСТКИЕ ПРАВИЛА (важнее всего остального):
1. Ответ — только JSON-объект: {"title","category","summary","slug","body","unused_images"}. Никакого текста вне JSON.
2. body — HTML-фрагмент ТОЛЬКО из компонентов скилла. Никаких <style>, <script>, атрибутов style (кроме --v и --cols), классов не из скилла.
3. Факты — только из слов автора и того, что видно на его скриншотах. Ничего не придумывай: ни цифр, ни героев, ни механик.
4. Картинки — только перечисленные, в виде <img src="{{img:N}}" alt="...">. Не вставленные перечисли в unused_images.
5. В героическом блоке после <h1> поставь {{meta}} — туда подставится дата и автор.
6. Язык — русский, голос автора и сленг игроков сохраняй.
7. category — строго одно из: %s."""


def system_prompt(categories):
    return (BASE % ", ".join(categories)) + "\n\n===== СКИЛЛ =====\n" + read("SKILL.md") + \
        "\n\n===== ГЛОССАРИЙ ИГРЫ =====\n" + read("glossary.md")


def build_messages(job):
    imgs = job.get("images") or []
    lines = [f"- {{{{img:{i['n']}}}}} — {i.get('caption') or 'без подписи'}" for i in imgs]
    head = (f"Автор: {job.get('author')}\nДата: {job.get('date')}\n"
            f"Формат: {'СОВЕТ (коротко: hero + один блок)' if job.get('kind') == 'tip' else 'РУКОВОДСТВО'}\n\n"
            + ("Скриншоты (в порядке, заданном автором):\n" + "\n".join(lines) if lines else "Скриншотов нет.") + "\n\n")
    if job.get("mode") == "edit":
        task = (f"Текущая памятка (body):\n<<<\n{job.get('current_body')}\n>>>\n\nПравки автора:\n<<<\n{job['text']}\n>>>\n\n"
                "Внеси правки, остальное не трогай. Верни полный JSON с обновлённым body.")
    else:
        task = f"Текст автора:\n<<<\n{job['text']}\n>>>\n\nСделай памятку. Верни JSON."
    parts = [{"type": "text", "text": head + task}]
    detail = "low" if job.get("mode") == "edit" else "auto"
    for i in imgs:
        st, raw = http("GET", i["url"], timeout=60)
        if st == 200 and raw:
            parts.append({"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(raw).decode(), "detail": detail}})
    return [{"role": "system", "content": system_prompt(job.get("categories") or [])},
            {"role": "user", "content": parts}]


def parse(raw):
    s = raw.strip()
    a, b = s.find("{"), s.rfind("}")
    if a < 0 or b <= a:
        raise ValueError("модель вернула не JSON")
    j = json.loads(s[a:b + 1])
    if not isinstance(j.get("body"), str) or len(j["body"]) < 50:
        raise ValueError("в ответе модели нет тела памятки")
    return {
        "title": str(j.get("title") or "Памятка")[:120], "category": str(j.get("category") or ""),
        "summary": str(j.get("summary") or "")[:200], "slug": str(j.get("slug") or ""), "body": j["body"],
        "unused_images": [int(x) for x in (j.get("unused_images") or []) if str(x).isdigit()],
    }


def openai(messages):
    body = {"model": os.environ.get("OPENAI_MODEL") or "gpt-6.2-sol", "messages": messages,
            "response_format": {"type": "json_object"},
            "max_completion_tokens": int(os.environ.get("OPENAI_MAX_TOKENS") or 32000)}
    if os.environ.get("OPENAI_REASONING_EFFORT"):
        body["reasoning_effort"] = os.environ["OPENAI_REASONING_EFFORT"]
    st, raw = http("POST", (os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com") + "/v1/chat/completions",
                   json.dumps(body).encode(), {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
                                               "Content-Type": "application/json"}, timeout=420)
    if st != 200:
        raise RuntimeError(f"OpenAI {st}: {raw[:300].decode('utf-8', 'replace')}")
    ch = json.loads(raw)["choices"][0]
    if ch.get("finish_reason") == "length":
        raise RuntimeError("OpenAI: ответ обрезан по лимиту токенов")
    return ch["message"]["content"] or ""


def deepseek(messages):
    flat = [{"role": m["role"], "content": m["content"] if isinstance(m["content"], str)
             else "\n".join(p["text"] for p in m["content"] if p["type"] == "text")} for m in messages]
    body = {"model": os.environ.get("DEEPSEEK_MODEL") or "deepseek-chat", "messages": flat,
            "response_format": {"type": "json_object"}, "max_tokens": 8192}
    st, raw = http("POST", "https://api.deepseek.com/chat/completions", json.dumps(body).encode(),
                   {"Authorization": f"Bearer {os.environ['DEEPSEEK_API_KEY']}", "Content-Type": "application/json"},
                   timeout=420)
    if st != 200:
        raise RuntimeError(f"DeepSeek {st}: {raw[:300].decode('utf-8', 'replace')}")
    return json.loads(raw)["choices"][0]["message"]["content"] or ""


def generate(messages):
    errors = []
    try:
        return parse(openai(messages)), "openai"
    except Exception as e:  # noqa: BLE001
        errors.append(str(e))
    if os.environ.get("DEEPSEEK_API_KEY"):
        try:
            return parse(deepseek(messages)), "deepseek"
        except Exception as e:  # noqa: BLE001
            errors.append(str(e))
    raise RuntimeError("; ".join(errors))


def notify(job, out):
    token, chat = os.environ.get("BOT_TOKEN"), job.get("chat_id")
    if not token or not chat:
        return
    if out["ok"]:
        text = f"✅ Памятка «{out['result']['title']}» готова. Открой студию, чтобы посмотреть и опубликовать."
    else:
        text = f"❌ Не получилось сделать памятку: {out['error'][:200]}"
    payload = {"chat_id": chat, "text": text,
               "reply_markup": {"inline_keyboard": [[{"text": "Открыть студию", "web_app": {"url": job.get("app_url")}}]]}}
    http("POST", f"https://api.telegram.org/bot{token}/sendMessage", json.dumps(payload).encode(),
         {"Content-Type": "application/json"}, timeout=30)


def studio(method, kind, data=None):
    url = f"{os.environ['STUDIO_URL'].rstrip('/')}/engine/{kind}/{os.environ['JOB_ID']}"
    return http(method, url, data, {"X-Engine-Secret": os.environ["ENGINE_SECRET"], "Content-Type": "application/json"},
                timeout=60)


def main():
    st, raw = studio("GET", "job")
    if st != 200:
        print(f"не удалось прочитать задание: {st}")
        return 1
    job = json.loads(raw)
    try:
        result, provider = generate(build_messages(job))
        out = {"ok": True, "provider": provider, "result": result}
    except Exception as e:  # noqa: BLE001
        out = {"ok": False, "error": str(e)[:300]}
    st, _ = studio("POST", "result", json.dumps(out, ensure_ascii=False).encode("utf-8"))
    print("result upload:", st, "| ok:", out["ok"], "| provider:", out.get("provider"), "|", out.get("error", ""))
    try:
        notify(job, out)
    except Exception as e:  # noqa: BLE001
        print("notify:", e)
    return 0 if out["ok"] and st < 300 else 1


if __name__ == "__main__":
    sys.exit(main())
