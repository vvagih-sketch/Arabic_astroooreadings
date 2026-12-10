import json, os

path_json = r"D:\ZODIAC CHANNEL GURU\Arabic_astroooreadings\output\translations_ar.json"
if os.path.exists(path_json):
    with open(path_json, encoding="utf-8") as f:
        tjson = json.load(f)
    tjson["Light a scented candle to create a serene atmosphere for conversation."] = "أشعل شمعة معطرة لخلق جو هادئ ومناسب للمحادثة."
    with open(path_json, "w", encoding="utf-8") as f:
        json.dump(tjson, f, indent=2, ensure_ascii=False)
    print("Updated translations_ar.json")

path_des = r"D:\ZODIAC CHANNEL GURU\Arabic_astroooreadings\designer.py"
with open(path_des, encoding="utf-8") as f:
    text = f.read()

idx = text.find("_CURATED_TRANSLATIONS = json.loads(r")
if idx != -1:
    end_triple = text.find("'''", idx)
    if end_triple != -1:
        new_item = ', "Light a scented candle to create a serene atmosphere for conversation.": "أشعل شمعة معطرة لخلق جو هادئ ومناسب للمحادثة."'
        text = text[:end_triple] + new_item + text[end_triple:]
        with open(path_des, "w", encoding="utf-8") as f:
            f.write(text)
        print("Updated _CURATED_TRANSLATIONS in designer.py")
