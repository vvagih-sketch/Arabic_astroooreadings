import json, os

path = r"D:\ZODIAC CHANNEL GURU\Arabic_astroooreadings\designer.py"
with open(path, encoding="utf-8") as f:
    text = f.read()

start = text.find("_CURATED_TRANSLATIONS =")
end = text.find("_PLANET_WORDS =")

new_block = '''_CURATED_TRANSLATIONS = json.loads(r\"\"\"{
    "Today, the Moon and Sun's journey through your 9th house invites you to explore new horizons with a blend of enthusiasm and wisdom.": "اليوم، يدعوك عبور القمر والشمس في بيتك التاسع إلى استكشاف آفاق جديدة بحماس وحكمة.",
    "Be open to new connections that expand your worldview.": "كن منفتحًا على تكوين علاقات جديدة توسّع نظرتك إلى العالم.",
    "Plan a short trip to a nearby park or nature reserve.": "خطّط لرحلة قصيرة إلى حديقة قريبة أو محمية طبيعية.",
    "With Mercury and Venus moving through your 8th and 7th houses, today invites you to deepen your connections and explore shared mysteries.": "مع انتقال عطارد والزهرة عبر بيتيك الثامن والسابع، يدعوك اليوم إلى تعميق روابطك واستكشاف الأمور الغامضة التي تجمعك بالآخرين.",
    "Be open to new partnerships that challenge and inspire you.": "كن منفتحًا على شراكات جديدة تتحدّى أفكارك وتلهمك.",
    "Taste a new flavor to broaden your culinary horizons.": "جرّب نكهة جديدة لتوسيع آفاقك في عالم الطهي.",
    "Mercury's movement through your 7th house invites you to engage in deep and meaningful conversations. Use this opportunity to express your thoughts clearly and connect with others on a profound level.": "يدعوك عبور عطارد في بيتك السابع إلى خوض أحاديث عميقة وذات معنى. اغتنم هذه الفرصة للتعبير عن أفكارك بوضوح والتواصل مع الآخرين بعمق.",
    "Be patient and understanding in your interactions. Your insights may surprise those around you.": "تحلَّ بالصبر والتفهّم في تعاملك مع الآخرين. فقد تفاجئ ملاحظاتك ورؤيتك من حولك.",
    "Write down your most intriguing ideas for the day.": "دوّن أكثر الأفكار التي تثير فضولك اليوم.",
    "Today, Venus in your 5th house of creativity sparks a playful energy, inviting you to express yourself through fun and enjoyable activities.": "اليوم، يضفي وجود الزهرة في بيتك الخامس، بيت الإبداع، أجواءً مرحة تشجّعك على التعبير عن نفسك من خلال أنشطة ممتعة ومسلية.",
    "Nurture your relationships with small, thoughtful gestures.": "عزّز علاقاتك بلفتات بسيطة تنمّ عن الاهتمام.",
    "Create a cozy reading nook for quiet contemplation.": "أنشئ ركنًا مريحًا للقراءة والتأمل بهدوء.",
    "Today, Mars moves through your 2nd house of resources, urging you to assert your worth confidently. Channel this drive into a personal project that enhances your sense of value.": "اليوم، يعبر المريخ بيتك الثاني، المرتبط بالموارد، ويحثّك على تأكيد قيمتك بثقة. وجّه هذه الطاقة نحو مشروع شخصي يعزّز إحساسك بقيمتك.",
    "Be generous with your time and attention to loved ones.": "كن كريمًا بوقتك واهتمامك مع أحبائك.",
    "Spend twenty minutes decluttering your workspace for clarity.": "خصّص عشرين دقيقة لترتيب مساحة عملك، فذلك يساعدك على صفاء الذهن.",
    "Today's alignment of Mercury and logic invites you to communicate with precision, honing your words to hit their mark.": "يدعوك التوافق بين عطارد والمنطق اليوم إلى التواصل بدقة وصياغة كلماتك بعناية لتصل رسالتك بوضوح.",
    "Show your affection through thoughtful, quiet gestures today.": "عبّر عن محبتك اليوم بلفتات هادئة تنمّ عن الاهتمام.",
    "Read an insightful book to sharpen your analytical skills.": "اقرأ كتابًا ثريًا بالأفكار لتنمية مهاراتك التحليلية.",
    "Today, Venus and the Sun form a dynamic duo, enhancing your ability to express and value your connections. Use this clarity to refine your interactions.": "اليوم، تشكّل الزهرة والشمس معًا طاقة متناغمة تعزّز قدرتك على التعبير عن علاقاتك وتقديرها. استثمر هذا الوضوح لتحسين طريقة تواصلك مع الآخرين.",
    "Be generous with your time, offering support where it's needed.": "كن كريمًا بوقتك، وقدّم الدعم لمن يحتاج إليه.",
    "Plant a small garden to nurture your growing relationships.": "ازرع حديقة صغيرة واعتنِ بها، كرمز لتنمية علاقاتك.",
    "Today, the Moon and Sun together in your 2nd house of resources enhance your natural value system, urging you to reassess your priorities.": "اليوم، يعزّز اجتماع القمر والشمس في بيتك الثاني، بيت الموارد، إحساسك بقيمتك ويحثّك على إعادة تقييم أولوياتك.",
    "Express your feelings through small, meaningful gestures.": "عبّر عن مشاعرك بلفتات صغيرة تحمل معنى عميقًا.",
    "Listen to a new album to discover fresh perspectives.": "استمع إلى ألبوم جديد لاكتشاف أفكار ووجهات نظر مختلفة.",
    "Jupiter's expansive influence may blur the lines between your personal views and those of others, prompting a broader perspective. Consider sharing your insights with a diverse group.": "قد يجعل تأثير المشتري الواسع الحدود بين آرائك الشخصية وآراء الآخرين أقل وضوحًا، ويدفعك إلى تبنّي منظور أشمل. فكّر في مشاركة أفكارك مع مجموعة متنوعة من الأشخاص.",
    "Today, the Sun and Mercury journey through your 12th house, inviting introspection and clarity. Use this reflective time to refine your ambitions.": "اليوم، يمرّ كلٌّ من الشمس وعطارد عبر بيتك الثاني عشر، ما يتيح لك التأمل واكتساب الوضوح. استثمر هذا الوقت الهادئ لمراجعة طموحاتك وصقلها.",
    "Balance your desire for discipline with a touch of self-compassion.": "وازن بين رغبتك في الانضباط والتعامل مع نفسك برفق.",
    "Create a quiet corner for your personal projects.": "أنشئ ركنًا هادئًا لمشروعاتك الشخصية.",
    "Today, Uranus' retrograde phase prompts a deep review of your commitments. Reflect on what truly matters in your relationships.": "اليوم، تدفعك حركة أورانوس التراجعية إلى مراجعة عميقة لالتزاماتك. تأمّل فيما يهمك حقًا في علاقاتك.",
    "Be patient and attentive in your interactions to avoid misunderstandings.": "تحلَّ بالصبر وأحسن الإصغاء في تعاملك مع الآخرين لتجنّب سوء الفهم.",
    "Organize a small, meaningful ritual to honor your personal values.": "نظّم طقسًا بسيطًا ذا معنى للاحتفاء بقيمك الشخصية.",
    "Neptune's retrograde phase asks you to delve into your inner world. Today, may you explore your dreams and creative endeavors with renewed clarity.": "تدعوك حركة نبتون التراجعية إلى التعمّق في عالمك الداخلي. وقد يكون اليوم مناسبًا لاستكشاف أحلامك ومشروعاتك الإبداعية برؤية متجددة.",
    "Create a serene space for your most vivid ideas to flourish.": "هيّئ مساحة هادئة تزدهر فيها أكثر أفكارك وضوحًا وإلهامًا."
}\"\"\")\n\n'''

text = text[:start] + new_block + text[end:]
with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("Fixed designer.py successfully.")
