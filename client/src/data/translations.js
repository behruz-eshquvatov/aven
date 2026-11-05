/**
 * Central dictionary for landing page translations across:
 * - en: English
 * - uz: O'zbek (current standard Latin)
 * - uz-latn: Özbek (new Latin with Turkish/Turkic diacritics: ö, ğ, ş, ç)
 * - ru: Русский
 */

export const landingTranslations = {
  header: {
    nav: {
      home: {
        en: "Home",
        uz: "Bosh sahifa",
        "uz-latn": "Baş sahifa",
        ru: "Главная",
      },
      howItWorks: {
        en: "How It Works",
        uz: "Qanday ishlaydi",
        "uz-latn": "Qanday işlaydi",
        ru: "Как это работает",
      },
      forStudents: {
        en: "For Students",
        uz: "Talabalar uchun",
        "uz-latn": "Talabalar uçun",
        ru: "Студентам",
      },
      forTeachers: {
        en: "For Teachers",
        uz: "O'qituvchilar uchun",
        "uz-latn": "O'qituvçilar uçun",
        ru: "Преподавателям",
      },
      pricing: {
        en: "Pricing",
        uz: "Narxlar",
        "uz-latn": "Narxlar",
        ru: "Цены",
      },
      faq: {
        en: "FAQ",
        uz: "FAQ",
        "uz-latn": "FAQ",
        ru: "Частые вопросы",
      },
    },
    getStarted: {
      en: "Get Started",
      uz: "Boshlash",
      "uz-latn": "Başlaş",
      ru: "Начать",
    },
    enterWorkspace: {
      en: "Enter Workspace",
      uz: "Tizimga kirish",
      "uz-latn": "Tizimga kiriş",
      ru: "Войти в кабинет",
    },
  },
  hero: {
    // English & Russian format: Prefix + "from" + Score + "to" + Score + "with AI"
    // Uzbek format: Prefix ("IELTS darajangizni") + Score + "dan" + Score + "gacha" + "oshiring" + "AI bilan"
    structure: {
      en: "prefix-from-to",
      ru: "prefix-from-to",
      uz: "uzbek-postfix",
      "uz-latn": "uzbek-postfix",
    },
    titlePrefix: {
      en: "Enhance your IELTS",
      ru: "Повысьте свой IELTS",
      uz: "IELTS darajangizni",
      "uz-latn": "IELTS daracangizni",
    },
    verbPostfix: {
      en: "",
      ru: "",
      uz: "oshiring",
      "uz-latn": "oşiring",
    },
    from: {
      en: "from",
      ru: "с",
      uz: "dan",
      "uz-latn": "dan",
    },
    to: {
      en: "to",
      ru: "до",
      uz: "gacha",
      "uz-latn": "gaça",
    },
    withAi: {
      en: "with",
      ru: "с помощью",
      uz: "bilan",
      "uz-latn": "bilan",
    },
    subtitle: {
      en: "We are building a more structured IELTS preparation experience with clearer accountability, and less wasted effort between tasks.",
      uz: "Biz aniq tahlil, tizimli nazorat va mashqlar oralig'ida behuda vaqt yo'qotmaslik orqali tartibli IELTS tayyorgarligini taqdim etamiz.",
      "uz-latn": "Biz aniq tahlil, tizimli nazorat va maşqlar oralig'ida behuda vaqt yo'qotmaslik orqali tartibli IELTS tayyorgarligini taqdim etamiz.",
      ru: "Структурированная подготовка к IELTS с точной аналитикой, прозрачным прогрессом и без лишней траты времени.",
    },
    interested: {
      en: "Interested?",
      uz: "Qiziqdingizmi?",
      "uz-latn": "Qiziqdingizmi?",
      ru: "Интересно?",
    },
    startNow: {
      en: "Start Now",
      uz: "Hoziroq boshlash",
      "uz-latn": "Haziroq başlaş",
      ru: "Начать сейчас",
    },
  },
  problems: {
    sectionTag: {
      en: "Problems & Solutions",
      uz: "Muammolar va Yechimlar",
      "uz-latn": "Muammolar va Yeçimlar",
      ru: "Проблемы и решения",
    },
    heading: {
      part1: {
        en: "IELTS progress stays ",
        uz: "Tizimsiz IELTS tayyorgarligi ",
        "uz-latn": "Tizimsiz IELTS tayyorgarligi ",
        ru: "Без структуры прогресс в IELTS остаётся ",
      },
      unclear: {
        en: "unclear",
        uz: "samarasiz",
        "uz-latn": "samarasiz",
        ru: "неясным",
      },
      part2: {
        en: " without structure. AI reveals the ",
        uz: " bo'lib qoladi. AI esa ",
        "uz-latn": " bölib qoladi. AI esa ",
        ru: ". ИИ выявляет ",
      },
      weak: {
        en: "weak",
        uz: "zaif",
        "uz-latn": "zaif",
        ru: "слабые",
      },
      part3: {
        en: " points.",
        uz: " nuqtalarni ko'rsatadi.",
        "uz-latn": " nuqtalarni körsatadi.",
        ru: " места.",
      },
    },
    intro: {
      en: "These four cases show where IELTS preparation usually breaks down: accountability, individual diagnosis, feedback timing, and realistic planning. The platform turns each one into a more measurable and structured process.",
      uz: "Ushbu to'rtta holat IELTS tayyorgarligida asosiy to'siqlarni ko'rsatadi: mustaqil mas'uliyat, shaxsiy diagnostika, o'z vaqtida berilgan fikr-mulohazalar va rejalashtirish. Platforma bularning har birini o'lchanadigan va tizimli jarayonga aylantiradi.",
      "uz-latn": "Uşbu törtta holat IELTS tayyorgarligida asosiy tösiqlarni körsatadi: mustaqil mas'uliyat, şaxsiy diagnostika, öz vaqtida berilgan fikr-mulohazalar va rejalaştiriş. Platforma bularning har birini ölçanadigan va tizimli carayonga aylantiradi.",
      ru: "Эти 4 примера показывают, где обычно буксует подготовка к IELTS: контроль самостоятельности, персональная диагностика, задержка обратной связи и нереалистичное планирование. Платформа превращает каждый из них в понятный и измеримый процесс.",
    },
    problemLabel: {
      en: "Problem is:",
      uz: "Muammo:",
      "uz-latn": "Muammo:",
      ru: "Проблема:",
    },
    solutionLabel: {
      en: "Solution",
      uz: "Yechim",
      "uz-latn": "Yeçim",
      ru: "Решение",
    },
    solutionIsLabel: {
      en: "Solution is:",
      uz: "Yechim:",
      "uz-latn": "Yeçim:",
      ru: "Решение:",
    },
    cards: [
      {
        id: "01",
        problem: {
          en: "In many IELTS centers, homework is marked as complete even when teachers cannot verify how honestly or independently it was done outside class.",
          uz: "Ko'plab o'quv markazlarida uy vazifasi darsdan tashqarida qanchalik mustaqil va halol bajarilganini tekshirishning imkoni bo'lmaydi.",
          "uz-latn": "Köplab öquv markazlarida uy vazifasi darsdan taşqarida qançalik mustaqil va halol bajarilganini tekşirişning imkoni bölmaydi.",
          ru: "Во многих центрах домашние задания засчитываются формально, хотя преподаватель не может проверить самостоятельность их выполнения вне аудитории.",
        },
        solution: {
          en: "The platform moves tasks into a controlled environment with restricted answer visibility, playback rules, repeated-attempt conditions, and behavioral tracking so both effort and performance become transparent.",
          uz: "Platforma vazifalarni nazorat ostidagi muhitga o'tkazadi: javoblarni yashirish, audio tinglash qoidalari, qayta urinish shartlari va faoliyat monitoringi harakat va natijani shaffof qiladi.",
          "uz-latn": "Platforma vazifalarni nazorat ostidagi muhitga ötkazadi: cavoblarni yaşiriş, audio tinglaş qoidalari, qayta uriniş şartlari va faoliyat monitoringi harakat va natijani şaffof qiladi.",
          ru: "Платформа переносит задания в контролируемую среду: строгие правила прослушивания, скрытые ответы до сдачи, учет попыток и поведенческая аналитика делают прогресс честным и прозрачным.",
        },
      },
      {
        id: "02",
        problem: {
          en: "Group teaching often hides individual weakness patterns, so students with similar band scores keep practicing without understanding which section or task type is actually blocking progress.",
          uz: "Guruh darslarida har bir o'quvchining shaxsiy bo'shliqlari sezilmay qoladi, shuning uchun o'xshash ballga ega o'quvchilar aynan qaysi savol turi to'sqinlik qilayotganini bilmay harakat qilaveradi.",
          "uz-latn": "Guruh darslarida har bir öquvçining şaxsiy böşliqlari sezilmay qoladi, şuning uçun öxşaş ballga ega öquvçilar aynan qaysi savol turi tösqinlik qilayotganini bilmay harakat qilaveradi.",
          ru: "Групповые занятия скрывают индивидуальные пробелы: студенты с похожим баллом тренируются наугад, не понимая, какой именно тип вопросов мешает росту.",
        },
        solution: {
          en: "The system analyzes each learner's task history and error distribution by section, question type, and repeated pattern, then recommends targeted follow-up practice instead of generic repetition.",
          uz: "Tizim har bir talabaning xatolar tarixini bo'lim, savol turi va takrorlanish chastotasi bo'yicha tahlil qiladi va umumiy mashqlar o'rniga aynan zaif nuqtalarga mo'ljallangan vazifalarni beradi.",
          "uz-latn": "Tizim har bir talabaning xatolar tarixini bölim, savol turi va takrorlaniş çastotasi böyiça tahlil qiladi va umumiy maşqlar örniga aynan zaif nuqtalarga mölcallangan vazifalarni beradi.",
          ru: "Система детально анализирует ошибки по каждому разделу и типу вопросов, рекомендуя точечную отработку слабых мест вместо шаблонного повторения.",
        },
      },
      {
        id: "03",
        problem: {
          en: "Traditional homework checking wastes lesson time and often produces delayed or unreliable feedback, especially for writing tasks that teachers cannot review immediately across multiple groups.",
          uz: "Uy vazifasini tekshirish dars vaqtini oladi va kechiktirilgan xulosalar beradi, ayniqsa bir nechta guruhlarda insho (writing) ishlarini o'z vaqtida tekshirish o'qituvchiga qiyinchilik tug'diradi.",
          "uz-latn": "Uy vazifasini tekşiriş dars vaqtini oladi va keçiktirilgan xulosalar beradi, ayniqsa bir neçta guruhlarda inşo (writing) işlarini öz vaqtida tekşiriş öqituvçiga qiyinçilik tug'diradi.",
          ru: "Традиционная проверка домашних заданий отнимает время урока, а фидбек задерживается — особенно по эссе (Writing), которые сложно оперативно проверить у десятков учеников.",
        },
        solution: {
          en: "Listening and reading can be evaluated instantly, while writing receives structured analysis on grammar, vocabulary, coherence, and task response, giving teachers earlier visibility and students fresher feedback.",
          uz: "Listening va reading lahzada tekshiriladi, writing esa grammatika, so'z boyligi, mantiqiy bog'liqlik va vazifa talablari bo'yicha tuzilgan tahlil oladi, bu esa o'qituvchi va o'quvchiga darhol aniq natijani ko'rsatadi.",
          "uz-latn": "Listening va reading lahzada tekşiriladi, writing esa grammatika, söz boyligi, mantiqiy bog'liqlik va vazifa talablari böyiça tuzilgan tahlil oladi, bu esa öqituvçi va öquvçiga darhol aniq natijani körsatadi.",
          ru: "Listening и Reading проверяются мгновенно, а Writing получает подробный разбор по грамматике, лексике, связности и раскрытию темы, экономя время учителя и давая ученику свежий фидбек.",
        },
      },
      {
        id: "04",
        problem: {
          en: "Students often begin with ambitious score goals but unrealistic timelines, which leads to early overexertion, discouragement, and a drop in consistency after the first wave of motivation fades.",
          uz: "O'quvchilar ko'pincha yuqori maqsad qo'yib, noaniq vaqt belgilaydilar. Bu esa tezda toliqishga, ruhiy tushkunlikka va motivatsiya so'ngach mashqlarni to'xtatib qo'yishga olib keladi.",
          "uz-latn": "Öquvçilar köpinça yuqori maqsad qöyib, noaniq vaqt belgilaydilar. Bu esa tezda toliqişga, ruhiy tuşkunlikka va motivatsiya söngaç maşqlarni töxtatib qöyişga olib keladi.",
          ru: "Студенты часто ставят завышенные цели без четкого графика, что приводит к быстрому выгоранию и потере регулярности, как только спадает первый энтузиазм.",
        },
        solution: {
          en: "The platform aligns target scores with real behavior data, forecasts realistic timelines, calculates the workload required for faster progress, and keeps students accountable through measurable daily progress indicators.",
          uz: "Platforma maqsadli ballni haqiqiy bilim darajasiga moslashtiradi, aniq muddatlarni hisoblab beradi va o'quvchini har kungi o'lchanadigan ko'rsatkichlar bilan doimiy intizomda ushlab turadi.",
          "uz-latn": "Platforma maqsadli ballni haqiqiy bilim daracasiga moslaştiradi, aniq muddatlarni hisoblab beradi va öquvçini har kungi ölçanadigan körsatkiçlar bilan doimiy intizomda uşlab turadi.",
          ru: "Платформа сопоставляет целевой балл с реальными результатами, прогнозирует точные сроки и поддерживает регулярную дисциплину через ежедневные показатели прогресса.",
        },
      },
    ],
  },
  students: {
    sectionTag: {
      en: "For Students",
      uz: "Talabalar uchun",
      "uz-latn": "Talabalar uçun",
      ru: "Студентам",
    },
    heading: {
      part1: {
        en: "One skill at a time makes progress feel more ",
        uz: "Har bir ko'nikma ustida alohida ishlash natijani yanada ",
        "uz-latn": "Har bir könikma ustida alohida işlaş natijani yanada ",
        ru: "Отработка каждого навыка по отдельности делает прогресс более ",
      },
      visible: {
        en: "visible",
        uz: "sezilarli",
        "uz-latn": "sezilarli",
        ru: "заметным",
      },
      calm: {
        en: "calm",
        uz: "xotirjam",
        "uz-latn": "xotircam",
        ru: "спокойным",
      },
      random: {
        en: "random",
        uz: "tasodifiy",
        "uz-latn": "tasodifiy",
        ru: "случайным",
      },
      part2: {
        en: ", ",
        uz: ", ",
        "uz-latn": ", ",
        ru: ", ",
      },
      part3: {
        en: ", and less ",
        uz: " va kamroq ",
        "uz-latn": " va kamroq ",
        ru: " и менее ",
      },
      part4: {
        en: ".",
        uz: " qiladi.",
        "uz-latn": " qiladi.",
        ru: ".",
      },
    },
    intro: {
      en: "Instead of mixing everything at once, the learning flow isolates one skill at a time so the next task is based on evidence, timing behavior, and recurring weakness patterns rather than guesswork. Each stage stays narrow on purpose, so students can see what they are practicing, what the system notices, how progress is measured, and what needs to become stable before the next layer of difficulty is unlocked.",
      uz: "Barcha ko'nikmalarni birdaniga aralashtirib yuborish o'rniga, ta'lim jarayoni har bir bo'limni alohida ajratib oladi. Shu sababli keyingi vazifa taxminlarga emas, balki aniq tahlil, sarflangan vaqt va takroriy xatolar modeliga tayanadi. Har bir bosqich maqsadli tor doirada saqlanadi — o'quvchi nima ustida ishlayotganini, tizim nimani aniqlayotganini va keyingi murakkablik darajasi ochilishi uchun nima barqaror bo'lishi kerakligini aniq ko'radi.",
      "uz-latn": "Barça könikmalarni birdaniga aralaştirib yuboriş örniga, ta'lim carayoni har bir bölimni alohida acratib oladi. Şu sababli keyingi vazifa taxminlarga emas, balki aniq tahlil, sarflangan vaqt va takroriy xatolar modeliga tayanadi. Har bir bosqiç maqsadli tor doirada saqlanadi — öquvçi nima ustida işlayotganini, tizim nimani aniqlayotganini va keyingi murakkablik daracasi oçilişi uçun nima barqaror bölişi kerakligini aniq köradi.",
      ru: "Вместо того чтобы смешивать всё подряд, система изолирует каждый навык. Следующее задание формируется на основе данных, тайминга и регулярных ошибок, а не догадок. Каждый этап целенаправленно сфокусирован: студент четко видит, что он отрабатывает, какие нюансы замечает система, как измеряется результат и что нужно закрепить перед переходом на следующий уровень сложности.",
    },
    labels: {
      whatYouPractice: {
        en: "What you practice",
        uz: "Nimalarni mashq qilasiz",
        "uz-latn": "Nimalarni maşq qilasiz",
        ru: "Что вы отрабатываете",
      },
      whatGetsDetected: {
        en: "What gets detected",
        uz: "Nimalar aniqlanadi",
        "uz-latn": "Nimalar aniqlanadi",
        ru: "Что отслеживает система",
      },
      howProgressIsMeasured: {
        en: "How progress is measured",
        uz: "Natija qanday o'lchanadi",
        "uz-latn": "Natija qanday ölçanadi",
        ru: "Как измеряется прогресс",
      },
      howNextStepUnlocks: {
        en: "How the next step unlocks",
        uz: "Keyingi bosqich qanday ochiladi",
        "uz-latn": "Keyingi bosqiç qanday oçiladi",
        ru: "Как открывается следующий шаг",
      },
    },
    tracks: [
      {
        key: "Listening",
        name: {
          en: "Listening",
          uz: "Listening",
          "uz-latn": "Listening",
          ru: "Listening (Аудирование)",
        },
        summary: {
          en: "Train attention, detail capture, and accuracy in a calmer, more measurable way.",
          uz: "E'tiborni jamlash, nozik detallarni ilg'ash va aniqlikni xotirjam hamda aniq ko'rsatkichlar bilan rivojlantiring.",
          "uz-latn": "E'tiborni camlaş, nozik detallarni ilg'aş va aniqlikni xotircam hamda aniq körsatkiçlar bilan rivoclantiring.",
          ru: "Тренируйте концентрацию, улавливание деталей и точность в спокойном, измеримом ритме.",
        },
        practices: [
          {
            en: "Targeted sections for distractors, spelling, and fast transitions",
            uz: "Chalg'ituvchi so'zlar, imlo xatolari va tezkor o'tishlar uchun maxsus mashqlar",
            "uz-latn": "Çalg'ituvçi sözlar, imlo xatolari va tezkor ötişlar uçun maxsus maşqlar",
            ru: "Специальные упражнения на распознавание дистракторов, правописание и быстрые переходы",
          },
          {
            en: "Short controlled sets before full-task escalation",
            uz: "To'liq testga o'tishdan oldin qisqa, nazorat ostidagi mashqlar to'plami",
            "uz-latn": "Töliq testga ötişdan oldin qisqa, nazorat ostidagi maşqlar töplami",
            ru: "Короткие управляемые блоки перед переходом к полноценным тестам",
          },
          {
            en: "Repeatable review loops that stay skill-specific",
            uz: "Aynan kerakli ko'nikmani mustahkamlovchi qayta ko'rib chiqish sikllari",
            "uz-latn": "Aynan kerakli könikmani mustahkamlovçi qayta körib çiqiş sikllari",
            ru: "Фокусные циклы разбора ошибок, закрепляющие конкретный навык",
          },
        ],
        detects: [
          {
            en: "Missed detail patterns",
            uz: "Tushirib qoldirilgan detallar modeli",
            "uz-latn": "Tuşirib qoldirilgan detallar modeli",
            ru: "Паттерны пропущенных деталей",
          },
          {
            en: "Spelling instability",
            uz: "Imlo xatolaridagi beqarorlik",
            "uz-latn": "Imlo xatolaridagi beqarorlik",
            ru: "Нестабильность в правописании",
          },
          {
            en: "Loss of focus in later sections",
            uz: "Keyingi qismlarda e'tiborning pasayishi",
            "uz-latn": "Keyingi qismlarda e'tiborning pasayişi",
            ru: "Потеря концентрации в заключительных частях",
          },
        ],
        measures: {
          en: "Track accuracy bands, retry behavior, and time spent reviewing weak question types.",
          uz: "Aniqlik darajasi, qayta urinishlar va zaif savollar ustida ishlashga sarflangan vaqtni hisoblab boring.",
          "uz-latn": "Aniqlik daracasi, qayta urinişlar va zaif savollar ustida işlaşga sarflangan vaqtni hisoblab boring.",
          ru: "Отслеживание динамики баллов, попыток и времени на разбор сложных для вас типов вопросов.",
        },
        unlocks: {
          en: "Prioritize the next listening block only when accuracy becomes more reliable, not just familiar.",
          uz: "Keyingi tinglash blokiga faqat natija shunchaki tanish emas, balki barqaror yuqori bo'lgandagina o'tasiz.",
          "uz-latn": "Keyingi tinglaş blokiga faqat natija şunçaki taniş emas, balki barqaror yuqori bölgandagina ötasiz.",
          ru: "Переход к следующему блоку аудирования происходит только тогда, когда точность становится стабильной, а не случайной.",
        },
      },
      {
        key: "Reading",
        name: {
          en: "Reading",
          uz: "Reading",
          "uz-latn": "Reading",
          ru: "Reading (Чтение)",
        },
        summary: {
          en: "Reduce wasted time by isolating the reason passage performance starts to break down.",
          uz: "Matnlarni ishlashda vaqt yo'qotish va xatolar yuzaga kelishining asl sabablarini aniqlab bartaraf eting.",
          "uz-latn": "Matnlarni işlaşda vaqt yöqotiş va xatolar yuzaga kelişining asl sabablarini aniqlab bartaraf eting.",
          ru: "Избавьтесь от потери времени, точно определив, на каком этапе чтения снижается результат.",
        },
        practices: [
          {
            en: "Pacing drills for passage 2 and 3",
            uz: "2 va 3-matnlar uchun tezlikni to'g'ri taqsimlash mashqlari",
            "uz-latn": "2 va 3-matnlar uçun tezlikni tög'ri taqsimlaş maşqlari",
            ru: "Отработка тайминга для 2-го и 3-го пассажей",
          },
          {
            en: "Scanning and keyword matching control",
            uz: "Matndan kalit so'zlarni tez va aniq topish ko'nikmasi",
            "uz-latn": "Matndan kalit sözlarni tez va aniq topiş könikmasi",
            ru: "Контроль быстрого сканирования текста и поиска ключевых слов",
          },
          {
            en: "Task-type repetition without random mixing",
            uz: "Aralash emas, aniq savol turlari bo'yicha tizimli takrorlash",
            "uz-latn": "Aralaş emas, aniq savol turlari böyiça tizimli takrorlaş",
            ru: "Отработка типов вопросов сериями, без бессистемного смешивания",
          },
        ],
        detects: [
          {
            en: "Slow passage starts",
            uz: "Matnni o'qishni sekin boshlash",
            "uz-latn": "Matnni öqişni sekin başlaş",
            ru: "Медленный старт и долгое погружение в текст",
          },
          {
            en: "Inference confusion",
            uz: "Mantiqiy xulosalarda adashish",
            "uz-latn": "Mantiqiy xulosalarda adaşiş",
            ru: "Трудности с вопросами на понимание подтекста (Inference)",
          },
          {
            en: "Time loss under pressure",
            uz: "Vaqt tig'izligida diqqatni yo'qotish",
            "uz-latn": "Vaqt tig'izligida diqqatni yöqotiş",
            ru: "Потеря времени и концентрации при ограничении по таймеру",
          },
        ],
        measures: {
          en: "Observe timing splits, completion quality, and question-type drift instead of using score alone.",
          uz: "Shunchaki umumiy ballga emas, balki har bir matnga ketgan vaqt, bajarish sifati va savol turlari dinamikasiga qarang.",
          "uz-latn": "Şunçaki umumiy ballga emas, balki har bir matnga ketgan vaqt, bacariş sifati va savol turlari dinamikasiga qarang.",
          ru: "Оценка не просто по общему баллу, а по сплитам времени, качеству выполнения и динамике каждого типа вопросов.",
        },
        unlocks: {
          en: "Increase task complexity only when pacing becomes dependable across several attempts.",
          uz: "Topshiriq murakkabligi faqat bir nechta urinishlar davomida vaqt me'yori barqarorlashgandagina oshiriladi.",
          "uz-latn": "Topşiriq murakkabligi faqat bir neçta urinişlar davomida vaqt me'yori barqarorlaşgandagina oşiriladi.",
          ru: "Повышение сложности заданий происходит только тогда, когда темп чтения закрепляется на серии тестов.",
        },
      },
      {
        key: "Writing",
        name: {
          en: "Writing",
          uz: "Writing",
          "uz-latn": "Writing",
          ru: "Writing (Письмо)",
        },
        summary: {
          en: "Move from generic advice to precise improvement in structure, relevance, and clarity.",
          uz: "Umumiy maslahatlardan insho tuzilishi, mavzuga mosligi va ravonligini aniq yaxshilashga o'ting.",
          "uz-latn": "Umumiy maslahatlardan inşo tuzilişi, mavzuga mosligi va ravonligini aniq yaxşilaşga öting.",
          ru: "Перейдите от общих фраз к точечному улучшению структуры, раскрытия темы и лексики.",
        },
        practices: [
          {
            en: "Focused work on cohesion, task response, and lexical range",
            uz: "Mantiqiy bog'liqlik (cohesion), mavzuni ochish (task response) va so'z boyligi ustida maqsadli ishlash",
            "uz-latn": "Mantiqiy bog'liqlik (cohesion), mavzuni oçiş (task response) va söz boyligi ustida maqsadli işlaş",
            ru: "Целевая работа над связностью (Cohesion), раскрытием темы (Task Response) и словарным запасом",
          },
          {
            en: "Revision loops built around one weakness at a time",
            uz: "Bir vaqtning o'zida bitta kamchilikni bartaraf etishga yo'naltirilgan tahrirlash",
            "uz-latn": "Bir vaqtning özida bitta kamçilikni bartaraf etişga yönaltirilgan tahrirlaş",
            ru: "Пошаговое редактирование: устранение одной конкретной ошибки за итерацию",
          },
          {
            en: "Structured prompts linked to feedback patterns",
            uz: "Xatolar tahliliga bog'langan maxsus tuzilgan mavzular",
            "uz-latn": "Xatolar tahliliga bog'langan maxsus tuzilgan mavzular",
            ru: "Структурированные темы заданий, привязанные к вашей истории ошибок",
          },
        ],
        detects: [
          {
            en: "Repetitive language",
            uz: "Takroriy va bir xil so'zlar",
            "uz-latn": "Takroriy va bir xil sözlar",
            ru: "Повторяющаяся лексика и тавтология",
          },
          {
            en: "Weak paragraph structure",
            uz: "Xatboshilarning sust tuzilishi",
            "uz-latn": "Xatboşilarning sust tuzilişi",
            ru: "Слабая структура параграфов",
          },
          {
            en: "Task response gaps",
            uz: "Mavzu to'liq ochilmay qolgan o'rinlar",
            "uz-latn": "Mavzu töliq oçilmay qolgan örinlar",
            ru: "Пробелы в раскрытии темы эссе",
          },
        ],
        measures: {
          en: "Surface pattern-level feedback that makes each draft more intentional and easier to compare.",
          uz: "Har bir yangi matnni oldingilaridan aniqroq, sifatliroq va qiyoslash oson bo'lishini ta'minlovchi chuqur tahlil.",
          "uz-latn": "Har bir yangi matnni oldingilaridan aniqroq, sifatliroq va qiyoslaş oson bölişini ta'minlovçi çuqur tahlil.",
          ru: "Глубокая аналитика на уровне паттернов, делающая каждый новый черновик более осознанным и сильным.",
        },
        unlocks: {
          en: "Recommend the next writing focus based on recurring evidence, not vague confidence.",
          uz: "Keyingi insho vazifasi shunchaki ishonchga emas, balki takroriy xatolar va aniq dalillarga asosan tavsiya etiladi.",
          "uz-latn": "Keyingi inşo vazifasi şunçaki işonçga emas, balki takroriy xatolar va aniq dalillarga asosan tavsiya etiladi.",
          ru: "Следующий фокус эссе предлагается на основе реальных фактов и статистики, а не интуиции.",
        },
      },
    ],
  },
  teachers: {
    sectionTag: {
      en: "Teacher collaboration",
      uz: "O'qituvchilar bilan hamkorlik",
      "uz-latn": "Öqituvçilar bilan hamkorlik",
      ru: "Сотрудничество с преподавателями",
    },
    heading: {
      part1: {
        en: "Built to give teachers ",
        uz: "O'qituvchilarga taxminlar emas, balki ",
        "uz-latn": "Öqituvçilarga taxminlar emas, balki ",
        ru: "Создано, чтобы дать преподавателям ",
      },
      evidence: {
        en: "evidence",
        uz: "aniq dalillarni",
        "uz-latn": "aniq dalillarni",
        ru: "факты",
      },
      part2: {
        en: ", not more guesswork.",
        uz: " taqdim etish uchun yaratilgan.",
        "uz-latn": " taqdim etiş uçun yaratilgan.",
        ru: ", а не догадки.",
      },
    },
    introP1: {
      en: "This platform is not meant to replace teachers or act as a full beginner learning system. It works as a serious support layer for students who already know the IELTS format and need more disciplined, measurable improvement.",
      uz: "Ushbu platforma o'qituvchilar o'rnini egallash yoki boshlang'ich ta'lim tizimi bo'lish uchun emas. U IELTS formati bilan allaqachon tanish bo'lgan va yanada intizomli, o'lchanadigan natijaga intilayotgan o'quvchilar uchun jiddiy yordamchi vositadir.",
      "uz-latn": "Uşbu platforma öqituvçilar örnini egallaş yoki başlang'iç ta'lim tizimi böliş uçun emas. U IELTS formati bilan allaqaçon taniş bölgan va yanada intizomli, ölçanadigan natijaga intilayotgan öquvçilar uçun ciddiy yordamçi vositadir.",
      ru: "Платформа не заменяет преподавателя и не предназначена для обучения с нуля. Это мощный инструмент поддержки для студентов, которые уже знают формат IELTS и стремятся к дисциплинированному, измеримому росту.",
    },
    introP2: {
      en: "The teacher side focuses on visibility: how tasks were completed, where weak patterns repeat, how much genuine effort is being invested, and whether progress is reliable enough to trust.",
      uz: "O'qituvchi boshqaruvi to'liq shaffoflikka tayanadi: topshiriqlar qanday bajarildi, qaysi zaif nuqtalar takrorlanmoqda, talaba qanchalik haqiqiy mehnat qilmoqda va natijalarga ishonish mumkinmi.",
      "uz-latn": "Öqituvçi başqaruvi töliq şaffoflikka tayanadi: topşiriqlar qanday bacarildi, qaysi zaif nuqtalar takrorlanmoqda, talaba qançalik haqiqiy mehnat qilmoqda va naticalarga işoniş mumkinmi.",
      ru: "Для преподавателя на первом месте прозрачность: как именно сдавалось задание, где повторяются пробелы, сколько реальных усилий вложено и можно ли доверять динамике баллов.",
    },
    teacherFocusLabel: {
      en: "Teacher focus:",
      uz: "O'qituvchi diqqat markazida:",
      "uz-latn": "Öqituvçi diqqat markazida:",
      ru: "Фокус преподавателя:",
    },
    platformResponseLabel: {
      en: "Platform response",
      uz: "Platforma yechimi",
      "uz-latn": "Platforma yeçimi",
      ru: "Решение платформы",
    },
    responseLabel: {
      en: "Response:",
      uz: "Yechim:",
      "uz-latn": "Yeçim:",
      ru: "Решение:",
    },
    cards: [
      {
        id: "01",
        title: {
          en: "Homework accountability",
          uz: "Uy vazifasiga mas'uliyat",
          "uz-latn": "Uy vazifasiga mas'uliyat",
          ru: "Контроль домашней работы",
        },
        copy: {
          en: "Tasks are completed inside a controlled environment with restricted answer visibility, playback rules, repeated-attempt conditions, and behavior tracking. Teachers can review not only the score, but also the honesty and effort behind it.",
          uz: "Topshiriqlar nazorat ostidagi muhitda bajariladi: javoblarni yashirish, audioni tinglash qoidalari, qayta urinishlar va faoliyat monitoringi. O'qituvchi nafaqat ballni, balki uning ortidagi halollik va mehnatni ham ko'ra oladi.",
          "uz-latn": "Topşiriqlar nazorat ostidagi muhitda bacariladi: cavoblarni yaşiriş, audioni tinglaş qoidalari, qayta urinişlar va faoliyat monitoringi. Öqituvçi nafaqat ballni, balki uning ortidagi halollik va mehnatni ham köra oladi.",
          ru: "Задания выполняются в контролируемой среде: ограничения на просмотр ответов, правила прослушивания, учет повторов и мониторинг действий. Преподаватель видит не просто итоговый балл, а честность и трудозатраты студента.",
        },
      },
      {
        id: "02",
        title: {
          en: "Individual diagnosis in group classes",
          uz: "Guruh darslarida individual diagnostika",
          "uz-latn": "Guruh darslarida individual diagnostika",
          ru: "Индивидуальная диагностика в группах",
        },
        copy: {
          en: "Instead of showing only a final result, the platform breaks errors down by section, task type, and repeated pattern. This helps teachers see whether a student is really blocked by Part 3 listening, map questions, multiple choice, or another specific weakness.",
          uz: "Tizim shunchaki umumiy ballni emas, balki xatolarni bo'limlar, savol turlari va takrorlanish modeli bo'yicha ajratib beradi. Bu o'qituvchiga o'quvchi aynan Listening Part 3, xarita savollari yoki boshqa aniq kamchilik tufayli to'xtab qolganini tushunishga yordam beradi.",
          "uz-latn": "Tizim şunçaki umumiy ballni emas, balki xatolarni bölimlar, savol turlari va takrorlaniş modeli böyiça acratib beradi. Bu öqituvçiga öquvçi aynan Listening Part 3, xarita savollari yoki başqa aniq kamçilik tufayli töxtab qolganini tuşunişga yordam beradi.",
          ru: "Вместо сухого итогового балла система раскладывает ошибки по разделам, типам вопросов и регулярным паттернам. Учитель сразу видит, в чем корень проблемы: в 3-й части аудирования, картах, множественном выборе или других пробелах.",
        },
      },
      {
        id: "03",
        title: {
          en: "Faster checking and feedback",
          uz: "Tezkor tekshirish va fikr-mulohaza",
          "uz-latn": "Tezkor tekşiriş va fikr-mulohaza",
          ru: "Быстрая проверка и обратная связь",
        },
        copy: {
          en: "Listening and reading tasks can be evaluated immediately, while writing receives structured analysis on grammar, vocabulary, coherence, and task response. Lesson time shifts away from repetitive checking and toward actual teaching decisions.",
          uz: "Listening va reading bir zumda tekshiriladi, writing esa grammatika, leksika, mantiq va topshiriq talablari bo'yicha tizimli baholanadi. Dars vaqti bir xil mashqlarni tekshirishdan bevosita sifatli o'qitish va muhim mavzularga yo'naltiriladi.",
          "uz-latn": "Listening va reading bir zumda tekşiriladi, writing esa grammatika, leksika, mantiq va topşiriq talablari böyiça tizimli baholanadi. Dars vaqti bir xil maşqlarni tekşirişdan bevosita sifatli öqitiş va muhim mavzularga yönaltiriladi.",
          ru: "Listening и Reading проверяются моментально, а Writing получает детальный разбор по грамматике, вокабуляру, связности и раскрытию темы. Время урока освобождается от рутинной проверки и направляется на живое преподавание.",
        },
      },
      {
        id: "04",
        title: {
          en: "Realistic planning and motivation",
          uz: "Haqiqiy rejalashtirish va motivatsiya",
          "uz-latn": "Haqiqiy rejalaştiriş va motivatsiya",
          ru: "Реалистичный план и мотивация",
        },
        copy: {
          en: "Teachers gain visibility into workload, consistency, and progress over time. That makes it easier to challenge unrealistic score timelines, reinforce disciplined study behavior, and guide students toward plans they can actually sustain.",
          uz: "O'qituvchilar yuklama, darslarga qatnashish intizomi va vaqt bo'yicha rivojlanishni to'liq ko'ra oladilar. Bu esa asossiz muddatlarni to'g'rilash, intizomli o'qish odatini shakllantirish va amalga oshishi mumkin bo'lgan rejalarni tuzish imkonini beradi.",
          "uz-latn": "Öqituvçilar yuklama, darslarga qatnaşiş intizomi va vaqt böyiça rivoclanişni töliq köra oladilar. Bu esa asossiz muddatlarni tög'rilaş, intizomli öqiş odatini şakllantiriş va amalga oşişi mumkin bölgan rejalarni tuziş imkonini beradi.",
          ru: "Преподаватель видит реальную нагрузку, регулярность и динамику ученика. Это помогает скорректировать завышенные ожидания по срокам, привить дисциплину и составить график, который студент действительно сможет выдержать.",
        },
      },
    ],
  },
  pricing: {
    sectionTag: {
      en: "Pricing plans",
      uz: "Tarif rejalari",
      "uz-latn": "Tarif rejalari",
      ru: "Тарифные планы",
    },
    heading: {
      part1: {
        en: "Choose the side of the platform that fits your ",
        uz: "Platformaning aynan sizning ",
        "uz-latn": "Platformaning aynan sizning ",
        ru: "Выберите вариант платформы под ваши ",
      },
      work: {
        en: "work",
        uz: "faoliyatingizga",
        "uz-latn": "faoliyatingizga",
        ru: "задачи",
      },
      part2: {
        en: ".",
        uz: " mos tomonini tanlang.",
        "uz-latn": " mos tomonini tanlang.",
        ru: ".",
      },
    },
    intro: {
      en: "Both subscriptions are built around the same idea: less guesswork, more evidence. Students get disciplined practice and clearer next steps. Teachers get visibility into effort, weak patterns, and progress quality before class even begins.",
      uz: "Har ikki obuna bitta g'oya asosida qurilgan: taxminlar emas, aniq faktlar. O'quvchilar intizomli amaliyot va aniq keyingi qadamlarni oladilar. O'qituvchilar esa dars boshlanishidan oldinoq talabaning harakati, zaif tomonlari va o'sish sifatini to'liq ko'radilar.",
      "uz-latn": "Har ikki obuna bitta g'oya asosida qurilgan: taxminlar emas, aniq faktlar. Öquvçilar intizomli amaliyot va aniq keyingi qadamlarni oladilar. Öqituvçilar esa dars başlanişidan oldinoq talabaning harakati, zaif tomonlari va ösiş sifatini töliq köradilar.",
      ru: "Обе подписки объединены общей философией: минимум догадок, максимум фактов. Студенты получают дисциплинированную подготовку и прозрачный маршрут. Преподаватели — полную картину усилий, пробелов и динамики учеников еще до начала урока.",
    },
    disclaimer: {
      en: "Pricing is shown here as a launch-ready structure and can be adjusted later if your student and teacher offers change.",
      uz: "Narxlar boshlang'ich tizim sifatida ko'rsatilgan va kelajakda takliflar o'zgarishiga qarab moslashtirilishi mumkin.",
      "uz-latn": "Narxlar başlang'iç tizim sifatida körsatilgan va kelacakda takliflar özgarişiga qarab moslaştirilişi mumkin.",
      ru: "Цены представлены в качестве стартовой структуры и могут корректироваться по мере развития предложений для студентов и преподавателей.",
    },
    startFreeTrial: {
      en: "Start Free Trial",
      uz: "Sinov muddatini boshlash",
      "uz-latn": "Sinov muddatini başlaş",
      ru: "Попробовать бесплатно",
    },
    beginNow: {
      en: "Begin now",
      uz: "Hoziroq boshlash",
      "uz-latn": "Haziroq başlaş",
      ru: "Начать сейчас",
    },
    perMonth: {
      en: "per month",
      uz: "oyiga",
      "uz-latn": "oyiga",
      ru: "в месяц",
    },
    plans: [
      {
        id: "student",
        audience: {
          en: "Student subscription",
          uz: "Talaba obunasi",
          "uz-latn": "Talaba obunasi",
          ru: "Подписка для студента",
        },
        description: {
          en: "A calmer plan for learners who want disciplined IELTS improvement without random practice.",
          uz: "Aralash mashqlarsiz, intizomli va xotirjam IELTS tayyorgarligini xohlovchilar uchun maxsus reja.",
          "uz-latn": "Aralaş maşqlarsiz, intizomli va xotircam IELTS tayyorgarligini xohlovçilar uçun maxsus reja.",
          ru: "Сфокусированный план для тех, кто хочет последовательно расти в баллах без хаотичных тестов.",
        },
        features: [
          {
            en: "Skill-based Listening, Reading, and Writing practice",
            uz: "Listening, Reading va Writing bo'yicha ko'nikmaga asoslangan amaliyot",
            "uz-latn": "Listening, Reading va Writing böyiça könikmaga asoslangan amaliyot",
            ru: "Практика Listening, Reading и Writing по отдельным навыкам",
          },
          {
            en: "Structured feedback with weak-pattern visibility",
            uz: "Zaif nuqtalarni ko'rsatuvchi tuzilgan tahlil va fikr-mulohazalar",
            "uz-latn": "Zaif nuqtalarni körsatuvçi tuzilgan tahlil va fikr-mulohazalar",
            ru: "Структурированный фидбек с наглядной картой слабых мест",
          },
          {
            en: "Progress tracking, timing behavior, and retry history",
            uz: "O'sish dinamikasi, vaqt sarfi va qayta urinishlar tarixi",
            "uz-latn": "Ösiş dinamikasi, vaqt sarfi va qayta urinişlar tarixi",
            ru: "Отслеживание динамики, поведенческого тайминга и истории попыток",
          },
          {
            en: "A desktop-first workflow built for serious preparation",
            uz: "Jiddiy tayyorgarlik uchun yaratilgan qulay desktop interfeys",
            "uz-latn": "Ciddiy tayyorgarlik uçun yaratilgan qulay desktop interfeys",
            ru: "Desktop-интерфейс, спроектированный для серьезной подготовки",
          },
        ],
        price: "$0.99",
      },
      {
        id: "teacher",
        audience: {
          en: "Teacher subscription",
          uz: "O'qituvchi obunasi",
          "uz-latn": "Öqituvçi obunasi",
          ru: "Подписка для преподавателя",
        },
        description: {
          en: "A class support layer for teachers who need visibility, accountability, and faster review.",
          uz: "Shaffoflik, talabalar mas'uliyati va tezkor tekshirishga muhtoj o'qituvchilar uchun qulay vosita.",
          "uz-latn": "Şaffoflik, talabalar mas'uliyati va tezkor tekşirişga muhtoc öqituvçilar uçun qulay vosita.",
          ru: "Инструмент для преподавателей, которым нужны прозрачность, контроль самостоятельности и быстрая проверка.",
        },
        features: [
          {
            en: "Student activity visibility across homework and retries",
            uz: "Uy vazifasi va takroriy urinishlar bo'yicha talabalar faolligi monitoringi",
            "uz-latn": "Uy vazifasi va takroriy urinişlar böyiça talabalar faolligi monitoringi",
            ru: "Полный мониторинг активности учеников по домашним заданиям и пересдачам",
          },
          {
            en: "Individual weakness tracking inside group teaching",
            uz: "Guruh darslarida har bir talabaning individual zaif tomonlarini ko'rish",
            "uz-latn": "Guruh darslarida har bir talabaning individual zaif tomonlarini köriş",
            ru: "Индивидуальный трекинг пробелов каждого студента в рамках групповых занятий",
          },
          {
            en: "Faster checking for reading and listening performance",
            uz: "Reading va listening bo'limlarini bir zumda avtomatik tekshirish",
            "uz-latn": "Reading va listening bölimlarini bir zumda avtomatik tekşiriş",
            ru: "Мгновенная автоматическая проверка секций Reading и Listening",
          },
          {
            en: "Better evidence for planning, feedback, and follow-up tasks",
            uz: "Dars rejasini tuzish, tahlil berish va keyingi mashqlar uchun aniq dalillar",
            "uz-latn": "Dars rejasini tuziş, tahlil beriş va keyingi maşqlar uçun aniq dalillar",
            ru: "Точные аналитические данные для составления уроков, фидбека и домашних заданий",
          },
        ],
        price: "$2.99",
      },
    ],
  },
  faq: {
    sectionTag: {
      en: "Frequently Asked Questions",
      uz: "Ko'p so'raladigan savollar",
      "uz-latn": "Köp söraladigan savollar",
      ru: "Часто задаваемые вопросы",
    },
    heading: {
      part1: {
        en: "Clear answers before you commit to a more ",
        uz: "Yanada ",
        "uz-latn": "Yanada ",
        ru: "Четкие ответы перед тем, как перейти к более ",
      },
      structured: {
        en: "structured",
        uz: "tizimli",
        "uz-latn": "tizimli",
        ru: "структурированной",
      },
      part2: {
        en: " way of preparing.",
        uz: " tayyorgarlikka kirishishdan oldin aniq javoblar.",
        "uz-latn": " tayyorgarlikka kirişişdan oldin aniq cavoblar.",
        ru: " подготовке.",
      },
    },
    stillNeedHelp: {
      en: "Still need help?",
      uz: "Yana savollaringiz bormi?",
      "uz-latn": "Yana savollaringiz bormi?",
      ru: "Остались вопросы?",
    },
    askAiPlaceholder: {
      en: "Ask AI anything about the platform...",
      uz: "Platforma haqida AI dan istalgan narsani so'rang...",
      "uz-latn": "Platforma haqida AI dan istalgan narsani sörang...",
      ru: "Спросите у ИИ о платформе...",
    },
    items: [
      {
        question: {
          en: "How is this different from doing many random IELTS tasks online?",
          uz: "Bu internetdagi ko'plab tasodifiy IELTS testlarini ishlashdan nimasi bilan farq qiladi?",
          "uz-latn": "Bu internetdagi köplab tasodifiy IELTS testlarini işlaşdan nimasi bilan farq qiladi?",
          ru: "Чем это отличается от сотен случайных тестов IELTS в интернете?",
        },
        answer: {
          en: "Clarity IELTS organizes practice around one visible weakness at a time instead of pushing learners through random task volume. The platform is designed to show what is going wrong, why that pattern keeps repeating, and what the next step should be before the learner moves on. That makes practice feel more structured, more measurable, and less dependent on guesswork or motivation alone.",
          uz: "AVEN IELTS tayyorgarlikni shunchaki mashqlar soniga emas, balki aynan ko'rinib turgan bitta zaiflikni bartaraf etishga yo'naltiradi. Platforma nimada xato bo'layotgani, nima uchun bu holat takrorlanayotgani va oldinga siljishdan oldin keyingi qadam nima bo'lishi kerakligini aniq ko'rsatadi. Bu esa tayyorgarlikni tizimli, o'lchanadigan va shunchaki taxmin yoki vaqtinchalik motivatsiyaga bog'liq bo'lmagan jarayonga aylantiradi.",
          "uz-latn": "AVEN IELTS tayyorgarlikni şunçaki maşqlar soniga emas, balki aynan körinib turgan bitta zaiflikni bartaraf etişga yönaltiradi. Platforma nimada xato bölayotgani, nima uçun bu holat takrorlanayotgani va oldinga silcişdan oldin keyingi qadam nima bölişi kerakligini aniq körsatadi. Bu esa tayyorgarlikni tizimli, ölçanadigan va şunçaki taxmin yoki vaqtinçalik motivatsiyaga bog'liq bölmagan carayonga aylantiradi.",
          ru: "Платформа организует практику вокруг одного конкретного слабого места, а не бездумного прорешивания тестов сотнями. Система показывает, где именно сбой, почему ошибка повторяется и каким должен быть следующий шаг. Подготовка становится структурированной, измеримой и независимой от перепадов мотивации.",
        },
      },
      {
        question: {
          en: "Can teachers monitor homework quality as well as completion?",
          uz: "O'qituvchilar uy vazifasining faqat bajarilganini emas, balki sifatini ham nazorat qila oladilarmi?",
          "uz-latn": "Öqituvçilar uy vazifasining faqat bacarilganini emas, balki sifatini ham nazorat qila oladilarmi?",
          ru: "Могут ли преподаватели контролировать качество выполнения домашней работы, а не только факт сдачи?",
        },
        answer: {
          en: "Yes. Teacher views are built to show more than simple completion status by surfacing time on task, repeated attempts, consistency, and suspicious activity markers. This helps teachers understand whether a student worked carefully, rushed through the task, or relied on patterns that deserve attention. The goal is to make pre-class review faster while still giving teachers better evidence for follow-up support.",
          uz: "Ha. O'qituvchi paneli oddiy bajarildi maqomidan tashqari vazifaga sarflangan vaqt, qayta urinishlar, muntazamlik va shubhali faoliyat belgilarini ko'rsatadi. Bu o'qituvchiga talaba topshiriqni qunt bilan bajardimi, shoshildimi yoki e'tibor talab qiluvchi boshqa usullardan foydalandimi — hammasini tushunishga yordam beradi.",
          "uz-latn": "Ha. Öqituvçi paneli oddiy bacarildi maqomidan taşqari vazifaga sarflangan vaqt, qayta urinişlar, muntazamlik va şubhali faoliyat belgilarini körsatadi. Bu öqituvçiga talaba topşiriqni qunt bilan bacardimi, şoşildimi yoki e'tibor talab qiluvçi başqa usullardan foydalandimi — hammasini tuşunişga yordam beradi.",
          ru: "Да. Панель преподавателя показывает не просто статус сдачи, а затраченное время, количество попыток, регулярность и маркеры подозрительной активности. Учитель сразу видит, делал ли студент тест добросовестно или спешил. Это экономит время до урока и дает точные данные для работы над ошибками.",
        },
      },
      {
        question: {
          en: "Is the platform suitable for adults preparing alongside work or study?",
          uz: "Platforma ish yoki o'qish bilan birga tayyorlanayotganlar uchun to'g'ri keladimi?",
          "uz-latn": "Platforma iş yoki öqiş bilan birga tayyorlanayotganlar uçun tög'ri keladimi?",
          ru: "Подходит ли платформа взрослым, совмещающим подготовку с работой или учебой?",
        },
        answer: {
          en: "That is the core audience. The workflow is designed for adults who are trying to prepare seriously while balancing university, work, family, or application deadlines. Instead of assuming unlimited study time, the platform aims to make each practice block more focused and easier to continue consistently. It is especially suited to learners who want visible progress without turning IELTS preparation into a second full-time job.",
          uz: "Aynan shu bizning asosiy auditoriyamiz. O'quv jarayoni universitet, ish, oila yoki hujjat topshirish muddatlarini hisobga olgan holda jiddiy tayyorlanayotganlar uchun maxsus moslashtirilgan. Cheksiz bo'sh vaqtni talab qilish o'rniga, har bir mashq bloki qisqa, aniq va muntazam davom ettirish oson qilib tuzilgan.",
          "uz-latn": "Aynan şu bizning asosiy auditoriyamiz. Öquv carayoni universitet, iş, oila yoki huccat topşiriş muddatlarini hisobga olgan holda ciddiy tayyorlanayotganlar uçun maxsus moslaştirilgan. Çeksiz böş vaqtni talab qiliş örniga, har bir maşq bloki qisqa, aniq va muntazam davom ettiriş oson qilib tuzilgan.",
          ru: "Это наша основная аудитория. Процесс рассчитан на тех, кто готовится параллельно с работой, вузом, семьей или дедлайнами поступления. Вместо требования сидеть часами платформа делает каждый учебный блок сфокусированным и реалистичным для ежедневного выполнения без перегрузок.",
        },
      },
      {
        question: {
          en: "Does the platform focus on all IELTS skills at once?",
          uz: "Platforma barcha IELTS ko'nikmalarini birdaniga o'rgatadimi?",
          "uz-latn": "Platforma barça IELTS könikmalarini birdaniga örgatanadimi?",
          ru: "Обучает ли платформа всем навыкам IELTS одновременно?",
        },
        answer: {
          en: "It can support the full exam, but it does not force everything to happen at once. The system is designed to prioritize one skill or even one sub-skill at a time so the learner can improve a real bottleneck before adding more complexity. This creates a calmer and more deliberate path, especially for people whose score is being held back by one unstable area rather than every skill equally.",
          uz: "Platforma to'liq imtihonni qamrab oladi, biroq hammasini bir vaqtning o'zida aralashtirib yubormaydi. Tizim avval bitta ko'nikmani yoki uning ichidagi aniq muammoni hal qilishga ustuvorlik beradi. Bu esa ballni bitta zaif bo'lim orqaga tortayotgan o'quvchilar uchun ancha xotirjam va aniq natijali yo'lni yaratadi.",
          "uz-latn": "Platforma töliq imtihonni qamrab oladi, biroq hammasini bir vaqtning özida aralaştirib yubormaydi. Tizim avval bitta könikmani yoki uning içidagi aniq muammoni hal qilişga ustuvorlik beradi. Bu esa ballni bitta zaif bölim orqaga tortayotgan öquvçilar uçun ança xotircam va aniq naticali yölni yaratadi.",
          ru: "Платформа охватывает весь экзамен, но не перегружает сразу всем объемом. Система выстраивает приоритеты: сначала изолируется и подтягивается ключевой пробел, и лишь затем сложность повышается. Это гарантирует спокойный, методичный прогресс, особенно если балл проседает из-за одного конкретного раздела.",
        },
      },
      {
        question: {
          en: "Is this available on mobile devices?",
          uz: "Bu mobil qurilmalarda ham ishlaydimi?",
          "uz-latn": "Bu mobil qurilmalarda ham işlaydimi?",
          ru: "Доступна ли платформа на мобильных устройствах?",
        },
        answer: {
          en: "The first release is intentionally desktop-first because the learning flow, dashboards, and feedback views are easier to use properly on a larger screen. On smaller devices, users see a branded fallback that asks them to continue on a laptop or desktop instead of squeezing the full experience into a limited layout. That decision is intentional and is meant to protect the clarity of the product rather than offer a weaker mobile version.",
          uz: "Dastlabki versiya ataylab kompyuter (desktop) uchun mo'ljallangan, chunki imtihon simulyatsiyasi, batafsil jadvallar va chuqur tahlilni katta ekranda ishlash ancha samaraliroq. Kichik ekranlarda esa to'liq imkoniyatlarni toraytirib noqulaylik yaratmaslik uchun noutbuk yoki kompyuterda davom ettirish tavsiya etiladi.",
          "uz-latn": "Dastlabki versiya ataylab kompyuter (desktop) uçun mölcallangan, çünki imtihon simulyatsiyasi, batafsil cadvallar va çuqur tahlilni katta ekranda işlaş ança samaraliroq. Kiçik ekranlarda esa töliq imkoniyatlarni toraytirib noqulaylik yaratmaslik uçun noutbuk yoki kompyuterda davom ettiriş tavsiya etiladi.",
          ru: "Первая версия намеренно спроектирована под компьютеры и ноутбуки (Desktop-first), так как реальный экзамен, тайминг, чтение длинных текстов и разбор эссе требуют полноценного экрана. На телефонах отображается интерфейс-уведомление с рекомендацией продолжить на ноутбуке, чтобы сохранить высокое качество подготовки.",
        },
      },
    ],
  },
  footer: {
    tagline: {
      en: "Structured IELTS preparation for serious goals. Calm dashboards, measurable progress, and teacher support for adults preparing with purpose.",
      uz: "Jiddiy maqsadlar uchun tizimli IELTS tayyorgarligi. Maqsadli tayyorgarlik ko'rayotganlar uchun xotirjam boshqaruv, o'lchanadigan natijalar va o'qituvchi nazorati.",
      "uz-latn": "Ciddiy maqsadlar uçun tizimli IELTS tayyorgarligi. Maqsadli tayyorgarlik köräyotganlar uçun xotircam başqaruvi, ölçanadigan naticalar va öqituvçi nazorati.",
      ru: "Структурированная подготовка к IELTS для серьезных целей. Спокойный интерфейс, измеримый прогресс и поддержка преподавателя для осознанной подготовки к экзамену.",
    },
    groups: [
      {
        title: {
          en: "Product",
          uz: "Mahsulot",
          "uz-latn": "Mahsulot",
          ru: "Продукт",
        },
        links: [
          {
            label: {
              en: "Home",
              uz: "Bosh sahifa",
              "uz-latn": "Baş sahifa",
              ru: "Главная",
            },
            to: "/",
          },
          {
            label: {
              en: "How It Works",
              uz: "Qanday ishlaydi",
              "uz-latn": "Qanday işlaydi",
              ru: "Как это работает",
            },
            to: "/#how-it-works",
          },
          {
            label: {
              en: "For Students",
              uz: "Talabalar uchun",
              "uz-latn": "Talabalar uçun",
              ru: "Студентам",
            },
            to: "/#students",
          },
          {
            label: {
              en: "For Teachers",
              uz: "O'qituvchilar uchun",
              "uz-latn": "Öqituvçilar uçun",
              ru: "Преподавателям",
            },
            to: "/#teachers",
          },
        ],
      },
      {
        title: {
          en: "Support",
          uz: "Qo'llash",
          "uz-latn": "Qöllaş",
          ru: "Поддержка",
        },
        links: [
          {
            label: {
              en: "Pricing",
              uz: "Narxlar",
              "uz-latn": "Narxlar",
              ru: "Цены",
            },
            to: "/#pricing",
          },
          {
            label: {
              en: "FAQ",
              uz: "Savol-javoblar",
              "uz-latn": "Savol-cavoblar",
              ru: "Частые вопросы",
            },
            to: "/#faq",
          },
          {
            label: {
              en: "Free Trial",
              uz: "Bepul sinov",
              "uz-latn": "Bepul sinov",
              ru: "Бесплатный период",
            },
            to: "/#pricing",
          },
        ],
      },
      {
        title: {
          en: "Explore",
          uz: "Bo'limlar",
          "uz-latn": "Bölimlar",
          ru: "Разделы",
        },
        links: [
          {
            label: {
              en: "Problems",
              uz: "Muammolar",
              "uz-latn": "Muammolar",
              ru: "Проблемы",
            },
            to: "/#how-it-works",
          },
          {
            label: {
              en: "Student Flow",
              uz: "Talaba tizimi",
              "uz-latn": "Talaba tizimi",
              ru: "Маршрут студента",
            },
            to: "/#students",
          },
          {
            label: {
              en: "Teacher View",
              uz: "O'qituvchi paneli",
              "uz-latn": "Öqituvçi paneli",
              ru: "Панель учителя",
            },
            to: "/#teachers",
          },
        ],
      },
    ],
    social: {
      en: "Social",
      uz: "Ijtimoiy tarmoqlar",
      "uz-latn": "Ictimoiy tarmoqlar",
      ru: "Соцсети",
    },
    copyright: {
      en: "Copyright 2026 AVEN.",
      uz: "Mualliflik huquqi 2026 AVEN.",
      "uz-latn": "Mualliflik huquqi 2026 AVEN.",
      ru: "Все права защищены 2026 AVEN.",
    },
    subline: {
      en: "Premium desktop-first IELTS preparation for serious goals.",
      uz: "Jiddiy maqsadlar uchun kompyuterga moslashtirilgan mukammal IELTS tayyorgash platformasi.",
      "uz-latn": "Ciddiy maqsadlar uçun kompyuterga moslaştirilgan mukammal IELTS tayyorgash platformasi.",
      ru: "Премиальная подготовка к IELTS на компьютере для серьезных целей.",
    },
  },
  askAi: {
    instruction: {
      en: "Ask about the platform, progress tracking, or teacher support",
      uz: "Platforma, natijalarni kuzatish yoki o'qituvchi yordami haqida so'rang",
      "uz-latn": "Platforma, natijalarni kuzatiş yoki öqituvçi yordami haqida sörayng",
      ru: "Спросите о платформе, отслеживании прогресса или поддержке преподавателя",
    },
    placeholder: {
      en: "Type your question here...",
      uz: "Savolingizni bu yerga yozing...",
      "uz-latn": "Savolingizni bu yerga yozing...",
      ru: "Введите ваш вопрос здесь...",
    },
    button: {
      en: "Ask AI",
      uz: "AI'dan so'rash",
      "uz-latn": "AI'dan söraş",
      ru: "Спросить AI",
    },
    thinking: {
      en: "Thinking...",
      uz: "O'ylanmoqda...",
      "uz-latn": "Öylanmoqda...",
      ru: "Думаю...",
    },
    responseLabel: {
      en: "Response",
      uz: "Javob",
      "uz-latn": "Cavob",
      ru: "Ответ",
    },
    defaultResponse: {
      en: "Ask anything about the platform, the learning flow, teacher visibility, or the desktop-first experience.",
      uz: "Platforma, o'quv jarayoni, o'qituvchi nazorati yoki desktop formati haqida istalgan narsani so'rang.",
      "uz-latn": "Platforma, öquv carayoni, öqituvçi nazorati yoki desktop formati haqida istalgan narsani sörayng.",
      ru: "Спросите что угодно о платформе, процессе обучения, контроле учителя или десктопном формате.",
    },
    teacherResponse: {
      en: "Teachers can review completion, time on task, repeated attempts, and weak-area patterns before class. The goal is to make support more practical and less dependent on guesswork.",
      uz: "O'qituvchilar darsdan oldin topshiriqlar bajarilishi, sarflangan vaqt, takroriy urinishlar va zaif nuqtalar tahlilini ko'rib chiqishlari mumkin. Maqsad — yordamni taxminlarga emas, aniq ma'lumotlarga tayangan holda ko'rsatishdir.",
      "uz-latn": "Öqituvçilar darsdan oldin topşiriqlar bacarilişi, sarflangan vaqt, takroriy urinişlar va zaif nuqtalar tahlilini körib çiqişlari mumkin. Maqsad — yordamni taxminlarga emas, aniq ma'lumotlarga tayangan holda körsatişdir.",
      ru: "Преподаватели могут видеть выполнение заданий, время работы, повторные попытки и слабые места еще до урока, чтобы помощь была максимально точной и предметной.",
    },
    skillResponse: {
      en: "Yes. The platform is designed to prioritize one skill at a time, so learners can focus on the bottleneck that is actually slowing score growth instead of mixing everything immediately.",
      uz: "Ha. Platforma bir vaqtning o'zida bitta ko'nikmaga diqqat qaratishga moslashtirilgan, shunda o'quvchilar birdaniga hammasini aralashtirib yubormay, ball o'sishiga xalal berayotgan asosiy muammoga e'tibor qaratadilar.",
      "uz-latn": "Ha. Platforma bir vaqtning özida bitta könikmaga diqqat qaratişga moslaştirilgan, şunda öquvçilar birdaniga hammasini aralaştirib yubormay, ball ösişiga xalal berayotgan asosiy muammoga e'tibor qaratadilar.",
      ru: "Да. Платформа помогает сфокусироваться на одном навыке за раз, устраняя конкретное узкое место, тормозящее общий балл, вместо распыления усилий.",
    },
    scoreResponse: {
      en: "The product is built around measurable progress toward a target score. It combines controlled practice, behavior tracking, and clearer feedback so improvement feels more reliable over time.",
      uz: "Platforma maqsadli ball sari aniq o'lchanadigan natijalar asosida qurilgan. U nazorat qilinadigan amaliyot, harakatlar tahlili va aniq fikr-mulohazalarni birlashtiradi.",
      "uz-latn": "Platforma maqsadli ball sari aniq ölçanadigan natijalar asosida qurilgan. U nazorat qilinadigan amaliyot, harakatlar tahlili va aniq fikr-mulohazalarni birlaştiradi.",
      ru: "Платформа ориентирована на достижение целевого балла через измеримый прогресс: контролируемую практику, аналитику привычек и четкую обратную связь.",
    },
    desktopResponse: {
      en: "The first release is intentionally desktop-first. Small screens show a branded fallback because the dashboards and sticky learning views are designed for laptop and desktop use.",
      uz: "Dastlabki versiya ataylab desktop formatiga moslangan. Qulay boshqaruv panellari va batafsil o'quv oynalari noutbuk va kompyuterlar uchun mo'ljallangan.",
      "uz-latn": "Dastlabki versiya ataylab desktop formatiga moslangan. Qulay başqaruv panellari va batafsil öquv oynalari noutbuk va kompyuterlar uçun mölcallangan.",
      ru: "Первая версия намеренно оптимизирована для компьютеров, так как подробные аналитические панели и рабочие экраны требуют достаточного экранного пространства.",
    },
    trialResponse: {
      en: "The interface currently presents a free-trial path to explore the workflow. Pricing details can be collected later, but the product experience is positioned as a premium structured support platform.",
      uz: "Interfeys platformani sinab ko'rish uchun bepul sinov muddatini taqdim etadi. Platforma jiddiy maqsadlar uchun yuqori darajadagi tizimli yordamchi sifatida yaratilgan.",
      "uz-latn": "Interfeys platformani sinab köriş uçun bepul sinov muddatini taqdim etadi. Platforma ciddiy maqsadlar uçun yuqori daracadagi tizimli yordamçi sifatida yaratilgan.",
      ru: "Интерфейс предлагает бесплатный пробный период для ознакомления. Платформа создана как премиальный инструмент системной подготовки.",
    },
    generalResponse: {
      en: "AVEN is a desktop-first IELTS preparation platform built for adults who need clear diagnostics, structured practice, and teacher collaboration. If you want, ask about a skill, a workflow, or how progress is measured.",
      uz: "AVEN — bu aniq diagnostika, tizimli amaliyot va o'qituvchi hamkorligiga muhtoj bo'lganlar uchun kompyuterga moslangan IELTS platformasidir.",
      "uz-latn": "AVEN — bu aniq diagnostika, tizimli amaliyot va öqituvçi hamkorligiga muhtoc bölganlar uçun kompyuterga moslangan IELTS platformasidir.",
      ru: "AVEN — платформа подготовки к IELTS для компьютеров, созданная для тех, кому нужны точная диагностика, системная практика и работа с преподавателем.",
    },
  },
  notFound: {
    title: {
      en: "Oops. This page is missing from the flow.",
      uz: "Kechirasiz. Bu sahifa topilmadi.",
      "uz-latn": "Keçirasiz. Bu sahifa topılmadı.",
      ru: "Упс. Эта страница не найдена.",
    },
    description: {
      en: "Let's get you back to the homepage so you can continue through the product normally.",
      uz: "Odatdagi tartibda davom etish uchun sizni bosh sahifaga qaytaramiz.",
      "uz-latn": "Odatdagi tartibda davom etiş uçun sizni baş sahifaga qaytaramiz.",
      ru: "Давайте вернемся на главную страницу, чтобы продолжить работу.",
    },
    takeMeHome: {
      en: "Take me home",
      uz: "Bosh sahifaga qaytish",
      "uz-latn": "Baş sahifaga qaytiş",
      ru: "На главную",
    },
  },
  desktopNotice: {
    title: {
      en: "Designed for Desktop",
      uz: "Kompyuter uchun moslashtirilgan",
      "uz-latn": "Kompyuter uçun moslaştırilgan",
      ru: "Создано для компьютеров",
    },
    subtitle: {
      en: "Designed for Desktop - Best IELTS Experience",
      uz: "Kompyuter uchun moslashtirilgan Eng qulay IELTS platformasi",
      "uz-latn": "Kompyuter uçun moslaştırilgan Eng qulay IELTS platformasi",
      ru: "Создано для компьютеров - Лучшая программа IELTS",
    },
    description: {
      en: "Aven is crafted specifically for desktop screens to mirror the official IELTS exam environment with full reading passages, audio controls, and typing workflows.",
      uz: "Aven to'liq o'qish matnlari, audio boshqaruv va yozish maydoni bilan rasmiy IELTS imtihon muhitini yaratish uchun maxsus kompyuter ekranlariga moslashtirilgan.",
      "uz-latn": "Aven töliq öqış matnları, audio başqaruv va yazısh maydonı bilan rasmiy IELTS imtihon muhıtini yaratış uçun maxsus kompyuter ekranlarıga moslaştırilgan.",
      ru: "Aven специально оптимизирован для больших экранов, воспроизводя условия реального экзамена IELTS с полными текстами, аудированием и клавиатурным вводом.",
    },
    subtext: {
      en: "For full access to practice tests and optimal learning, please open Aven on your computer next time.",
      uz: "Amaliyot testlaridan to'liq foydalanish va qulay ta'lim olish uchun keyingi safar Aven-ni kompyuterda oching.",
      "uz-latn": "Amalıyot testlarıdan töliq foydalanış va qulay ta'lim oliş uçun keyingi safar Aven-ni kompyuterda oçing.",
      ru: "Для полноценного доступа к тестам и комфортного обучения, пожалуйста, откройте Aven на компьютере.",
    },
    continueToWorkspace: {
      en: "Continue to workspace",
      uz: "Ish maydoniga o'tish",
      "uz-latn": "İş maydonıga ötiş",
      ru: "Перейти в кабинет",
    },
  },
};
