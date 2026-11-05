/**
 * Auth Translations dictionary supporting:
 * - en: English
 * - uz: O'zbek (current Latin)
 * - uz-latn: Özbek (new Latin with ö, ğ, ş, ç)
 * - ru: Русский
 */

export const authTranslations = {
  common: {
    backHome: {
      en: "Back home",
      uz: "Bosh sahifaga qaytish",
      "uz-latn": "Baş sahifaga qaytiş",
      ru: "На главную",
    },
    backToAuth: {
      en: "Back to auth",
      uz: "Kirish sahifasiga qaytish",
      "uz-latn": "Kiriş sahifasiga qaytiş",
      ru: "Назад к авторизации",
    },
    checkingSession: {
      en: "Checking your session...",
      uz: "Sessiyangiz tekshirilmoqda...",
      "uz-latn": "Sessiyangiz tekşirilmoqda...",
      ru: "Проверка сессии...",
    },
    processing: {
      en: "Processing...",
      uz: "Yuklanmoqda...",
      "uz-latn": "Yuklanmoqda...",
      ru: "Обработка...",
    },
    sending: {
      en: "Sending...",
      uz: "Yuborilmoqda...",
      "uz-latn": "Yuborilmoqda...",
      ru: "Отправка...",
    },
    hidePassword: {
      en: "Hide password",
      uz: "Parolni yashirish",
      "uz-latn": "Parolni yaşiriş",
      ru: "Скрыть пароль",
    },
    showPassword: {
      en: "Show password",
      uz: "Parolni ko'rsatish",
      "uz-latn": "Parolni körsatiş",
      ru: "Показать пароль",
    },
    hideConfirmPassword: {
      en: "Hide confirmation password",
      uz: "Tasdiqlash parolini yashirish",
      "uz-latn": "Tasdiqlaş parolini yaşiriş",
      ru: "Скрыть подтверждение пароля",
    },
    showConfirmPassword: {
      en: "Show confirmation password",
      uz: "Tasdiqlash parolini ko'rsatish",
      "uz-latn": "Tasdiqlaş parolini körsatiş",
      ru: "Показать подтверждение пароля",
    },
    errors: {
      allFieldsRequired: {
        en: "Please fill in all required fields.",
        uz: "Iltimos, barcha majburiy maydonlarni to'ldiring.",
        "uz-latn": "Iltimos, barça macburiy maydonlarni töldiring.",
        ru: "Пожалуйста, заполните все обязательные поля.",
      },
      nameMinLength: {
        en: "Full name must be at least 2 characters.",
        uz: "Ism-familiya kamida 2 belgidan iborat bo'lishi kerak.",
        "uz-latn": "İsm-familiya kamida 2 belgidan iborat bölişi kerak.",
        ru: "Имя должно содержать не менее 2 символов.",
      },
      invalidEmail: {
        en: "Please enter a valid email address.",
        uz: "Iltimos, to'g'ri elektron pochta manzilini kiriting.",
        "uz-latn": "Iltimos, tög'ri elektron poçta manzilini kiriting.",
        ru: "Пожалуйста, введите корректный адрес эл. почты.",
      },
      passwordMinLength: {
        en: "Password must be at least 8 characters.",
        uz: "Parol kamida 8 ta belgidan iborat bo'lishi kerak.",
        "uz-latn": "Parol kamida 8 ta belgidan iborat bölişi kerak.",
        ru: "Пароль должен быть не менее 8 символов.",
      },
      passwordMismatch: {
        en: "Passwords do not match.",
        uz: "Parollar bir-biriga mos kelmadi.",
        "uz-latn": "Parollar bir-biriga mos kelmadi.",
        ru: "Пароли не совпадают.",
      },
      authFailed: {
        en: "Authentication failed.",
        uz: "Kirishda xatolik yuz berdi.",
        "uz-latn": "Kirişda xatolik yuz berdi.",
        ru: "Ошибка аутентификации.",
      },
    },
  },
  studentAuth: {
    modes: {
      login: {
        label: {
          en: "Log in",
          uz: "Kirish",
          "uz-latn": "Kiriş",
          ru: "Вход",
        },
        title: {
          en: "Return to your study flow.",
          uz: "O'qishingizga qayting.",
          "uz-latn": "Öqişingizga qayting.",
          ru: "Вернитесь к процессу обучения.",
        },
        submitLabel: {
          en: "Enter workspace",
          uz: "Kirish",
          "uz-latn": "Kiriş",
          ru: "Войти в кабинет",
        },
        success: {
          en: "Login successful.",
          uz: "Muvaffaqiyatli tizimga kirildi.",
          "uz-latn": "Muvaffaqiyatli tizimga kirildi.",
          ru: "Успешный вход.",
        },
      },
      signup: {
        label: {
          en: "Sign up",
          uz: "Ro'yxatdan o'tish",
          "uz-latn": "Röyxatdan ötiş",
          ru: "Регистрация",
        },
        title: {
          en: "Start with a cleaner system.",
          uz: "Aniq va tartibli tizim bilan boshlang.",
          "uz-latn": "Aniq va tartibli tizim bilan başlang.",
          ru: "Начните с четкой и понятной системы.",
        },
        submitLabel: {
          en: "Create account",
          uz: "Hisob yaratish",
          "uz-latn": "Hisob yaratiş",
          ru: "Создать аккаунт",
        },
        success: {
          en: "Account created successfully.",
          uz: "Hisob muvaffaqiyatli yaratildi.",
          "uz-latn": "Hisob muvaffaqiyatli yaratildi.",
          ru: "Аккаунт успешно создан.",
        },
      },
    },
    fields: {
      fullName: {
        label: {
          en: "Full name",
          uz: "To'liq ismingiz",
          "uz-latn": "Töliq ismingiz",
          ru: "Полное имя",
        },
        placeholder: {
          en: "Amina Jurayeva",
          uz: "Amina Jo'rayeva",
          "uz-latn": "Amina Cörayeva",
          ru: "Амина Джураева",
        },
      },
      email: {
        label: {
          en: "Email",
          uz: "Elektron pochta",
          "uz-latn": "Elektron poçta",
          ru: "Электронная почта",
        },
        placeholder: {
          en: "you@example.com",
          uz: "siz@namuna.uz",
          "uz-latn": "siz@namuna.uz",
          ru: "you@example.com",
        },
      },
      password: {
        label: {
          en: "Password",
          uz: "Parol",
          "uz-latn": "Parol",
          ru: "Пароль",
        },
        placeholder: {
          en: "Enter password",
          uz: "Parolni kiriting",
          "uz-latn": "Parolni kiriting",
          ru: "Введите пароль",
        },
      },
      confirm: {
        label: {
          en: "Confirm",
          uz: "Tasdiqlang",
          "uz-latn": "Tasdiqlang",
          ru: "Подтверждение",
        },
        placeholder: {
          en: "Repeat password",
          uz: "Parolni takrorlang",
          "uz-latn": "Parolni takrorlang",
          ru: "Повторите пароль",
        },
      },
      keepSignedIn: {
        en: "Keep me signed in",
        uz: "Meni tizimda eslab qolish",
        "uz-latn": "Meni tizimda eslab qoliş",
        ru: "Запомнить меня",
      },
      sendStudyTips: {
        en: "Send study tips",
        uz: "Foydali o'quv maslahatlarini yuborish",
        "uz-latn": "Foydali öquv maslahatlarini yuboriş",
        ru: "Присылать советы по подготовке",
      },
    },
    links: {
      needTeacherAuth: {
        en: "Need teacher auth?",
        uz: "O'qituvchi sifatida kirasizmi?",
        "uz-latn": "Öqituvçi sifatida kirasizmi?",
        ru: "Нужен вход для преподавателя?",
      },
      teacherAuthLink: {
        en: "Teacher auth",
        uz: "O'qituvchi bo'limi",
        "uz-latn": "Öqituvçi bölimi",
        ru: "Вход для учителей",
      },
      forgotPassword: {
        en: "Forgot password?",
        uz: "Parolingizni unutdingizmi?",
        "uz-latn": "Parolingizni unutdingizmi?",
        ru: "Забыли пароль?",
      },
      clickHere: {
        en: "Click here",
        uz: "Bu yerni bosing",
        "uz-latn": "Bu yerni bosing",
        ru: "Нажмите здесь",
      },
    },
  },
  teacherAuth: {
    modes: {
      login: {
        label: {
          en: "Teacher log in",
          uz: "O'qituvchi kirishi",
          "uz-latn": "Öqituvçi kirişi",
          ru: "Вход для преподавателя",
        },
        title: {
          en: "Return to your teacher workflow.",
          uz: "O'qituvchi ish panelingizga qayting.",
          "uz-latn": "Öqituvçi iş panelingizga qayting.",
          ru: "Вернитесь в панель преподавателя.",
        },
        submitLabel: {
          en: "Enter teacher view",
          uz: "O'qituvchi paneliga kirish",
          "uz-latn": "Öqituvçi paneliga kiriş",
          ru: "Войти как преподаватель",
        },
        success: {
          en: "Teacher login successful.",
          uz: "O'qituvchi tizimiga muvaffaqiyatli kirildi.",
          "uz-latn": "Öqituvçi tizimiga muvaffaqiyatli kirildi.",
          ru: "Успешный вход в аккаунт учителя.",
        },
      },
      signup: {
        label: {
          en: "Teacher sign up",
          uz: "O'qituvchi ro'yxatdan o'tishi",
          "uz-latn": "Öqituvçi röyxatdan ötişi",
          ru: "Регистрация для преподавателя",
        },
        title: {
          en: "Request access for your classroom.",
          uz: "Sinfingiz uchun tizimga kirishni oching.",
          "uz-latn": "Sinfingiz uçun tizimga kirişni oçing.",
          ru: "Запросите доступ для вашего класса.",
        },
        submitLabel: {
          en: "Create teacher account",
          uz: "O'qituvchi hisobini yaratish",
          "uz-latn": "Öqituvçi hisobini yaratiş",
          ru: "Создать аккаунт учителя",
        },
        success: {
          en: "Teacher account created successfully.",
          uz: "O'qituvchi hisobi muvaffaqiyatli yaratildi.",
          "uz-latn": "Öqituvçi hisobi muvaffaqiyatli yaratildi.",
          ru: "Аккаунт учителя успешно создан.",
        },
      },
    },
    fields: {
      fullName: {
        label: {
          en: "Full name",
          uz: "To'liq ismingiz",
          "uz-latn": "Töliq ismingiz",
          ru: "Полное имя",
        },
        placeholder: {
          en: "Amina Jurayeva",
          uz: "Amina Jo'rayeva",
          "uz-latn": "Amina Cörayeva",
          ru: "Амина Джураева",
        },
      },
      workEmail: {
        label: {
          en: "Work email",
          uz: "Ishchi elektron pochta",
          "uz-latn": "İşçi elektron poçta",
          ru: "Рабочий email",
        },
        placeholder: {
          en: "teacher@school.edu",
          uz: "oqituvchi@maktab.uz",
          "uz-latn": "oqituvçi@maktab.uz",
          ru: "teacher@school.edu",
        },
      },
      organization: {
        label: {
          en: "Organization",
          uz: "O'quv markazi / Tashkilot",
          "uz-latn": "Öquv markazi / Taşkilot",
          ru: "Учебный центр / Организация",
        },
        placeholder: {
          en: "Search organization",
          uz: "Tashkilotni qidiring",
          "uz-latn": "Taşkilotni qidiring",
          ru: "Поиск организации",
        },
        searching: {
          en: "Searching...",
          uz: "Qidirilmoqda...",
          "uz-latn": "Qidirilmoqda...",
          ru: "Поиск...",
        },
        notFound: {
          en: "No organization found",
          uz: "Tashkilot topilmadi",
          "uz-latn": "Taşkilot topilmadi",
          ru: "Организация не найдена",
        },
        requiredError: {
          en: "Please select an organization from the list.",
          uz: "Iltimos, ro'yxatdan tashkilotni tanlang.",
          "uz-latn": "Iltimos, röyxatdan taşkilotni tanlang.",
          ru: "Пожалуйста, выберите организацию из списка.",
        },
        existingOrgs: {
          en: "Registered Organizations",
          uz: "Mavjud tashkilotlar",
          "uz-latn": "Mavjud taşkilotlar",
          ru: "Зарегистрированные организации",
        },
        allOrgs: {
          en: "Suggested Organizations",
          uz: "Tavsiya etilgan tashkilotlar",
          "uz-latn": "Tavsiya etilgan taşkilotlar",
          ru: "Рекомендуемые организации",
        },
        verifiedBadge: {
          en: "Verified partner",
          uz: "Tasdiqlangan hamkor",
          "uz-latn": "Tasdiqlangan hamkor",
          ru: "Подтвержденный партнер",
        },
      },
      password: {
        label: {
          en: "Password",
          uz: "Parol",
          "uz-latn": "Parol",
          ru: "Пароль",
        },
        placeholder: {
          en: "Enter password",
          uz: "Parolni kiriting",
          "uz-latn": "Parolni kiriting",
          ru: "Введите пароль",
        },
      },
      confirmPassword: {
        label: {
          en: "Confirm password",
          uz: "Parolni tasdiqlang",
          "uz-latn": "Parolni tasdiqlang",
          ru: "Подтверждение пароля",
        },
        placeholder: {
          en: "Repeat password",
          uz: "Parolni takrorlang",
          "uz-latn": "Parolni takrorlang",
          ru: "Повторите пароль",
        },
      },
      keepSignedIn: {
        en: "Keep me signed in",
        uz: "Meni tizimda eslab qolish",
        "uz-latn": "Meni tizimda eslab qoliş",
        ru: "Запомнить меня",
      },
      sendOnboardingUpdates: {
        en: "Send onboarding updates",
        uz: "O'qituvchilar uchun yangiliklarni yuborish",
        "uz-latn": "Öqituvçilar uçun yangiliklarni yuboriş",
        ru: "Присылать новости для преподавателей",
      },
    },
    links: {
      lookingForStudent: {
        en: "Looking for student login?",
        uz: "Talaba sifatida kirmoqchimisiz?",
        "uz-latn": "Talaba sifatida kirmoqçimisiz?",
        ru: "Ищете вход для студента?",
      },
      studentAuthLink: {
        en: "Student auth",
        uz: "Talaba bo'limi",
        "uz-latn": "Talaba bölimi",
        ru: "Вход для студентов",
      },
      forgotPassword: {
        en: "Forgot password?",
        uz: "Parolingizni unutdingizmi?",
        "uz-latn": "Parolingizni unutdingizmi?",
        ru: "Забыли пароль?",
      },
      clickHere: {
        en: "Click here",
        uz: "Bu yerni bosing",
        "uz-latn": "Bu yerni bosing",
        ru: "Нажмите здесь",
      },
    },
  },
  forgotPassword: {
    badge: {
      en: "Password reset",
      uz: "Parolni tiklash",
      "uz-latn": "Parolni tiklaş",
      ru: "Сброс пароля",
    },
    title: {
      en: "Reset your access.",
      uz: "Tizimga kirishni tiklang.",
      "uz-latn": "Tizimga kirişni tiklang.",
      ru: "Восстановите доступ.",
    },
    heading: {
      en: "We'll send a reset link.",
      uz: "Tiklash havolasini yuboramiz.",
      "uz-latn": "Tiklaş havolasini yuboramiz.",
      ru: "Мы отправим ссылку для сброса.",
    },
    emailField: {
      label: {
        en: "Email",
        uz: "Elektron pochta",
        "uz-latn": "Elektron poçta",
        ru: "Электронная почта",
      },
      placeholder: {
        en: "you@example.com",
        uz: "siz@namuna.uz",
        "uz-latn": "siz@namuna.uz",
        ru: "you@example.com",
      },
      helper: {
        en: "Use the email tied to your account.",
        uz: "Hisobingizga ulangan elektron pochtadan foydalaning.",
        "uz-latn": "Hisobingizga ulangan elektron poçtadan foydalaning.",
        ru: "Используйте почту, привязанную к вашему аккаунту.",
      },
      requiredError: {
        en: "Email is required.",
        uz: "Elektron pochta kiritilishi shart.",
        "uz-latn": "Elektron poçta kiritilişi şart.",
        ru: "Требуется адрес эл. почты.",
      },
    },
    submitButton: {
      en: "Send reset link",
      uz: "Tiklash havolasini yuborish",
      "uz-latn": "Tiklaş havolasini yuboriş",
      ru: "Отправить ссылку для сброса",
    },
    links: {
      needStudentAccess: {
        en: "Need student access instead?",
        uz: "Buning o'rniga talaba kirishi kerakmi?",
        "uz-latn": "Buning o'rniga talaba kirişi kerakmi?",
        ru: "Нужен вход для студента?",
      },
      needTeacherAccess: {
        en: "Need teacher access instead?",
        uz: "Buning o'rniga o'qituvchi kirishi kerakmi?",
        "uz-latn": "Buning o'rniga öqituvçi kirişi kerakmi?",
        ru: "Нужен вход для преподавателя?",
      },
      studentAuthLabel: {
        en: "Student auth",
        uz: "Talaba kirishi",
        "uz-latn": "Talaba kirişi",
        ru: "Вход студента",
      },
      teacherAuthLabel: {
        en: "Teacher auth",
        uz: "O'qituvchi kirishi",
        "uz-latn": "Öqituvçi kirişi",
        ru: "Вход учителя",
      },
      rememberedPassword: {
        en: "Remembered your password?",
        uz: "Parolingiz yodingizga tushdimi?",
        "uz-latn": "Parolingiz yodingizga tuşdimi?",
        ru: "Вспомнили свой пароль?",
      },
      backToLogin: {
        en: "Back to login",
        uz: "Kirishga qaytish",
        "uz-latn": "Kirişga qaytiş",
        ru: "Вернуться ко входу",
      },
    },
  },
  resetPassword: {
    badge: {
      en: "Password reset",
      uz: "Parolni tiklash",
      "uz-latn": "Parolni tiklaş",
      ru: "Сброс пароля",
    },
    title: {
      en: "Choose a new password.",
      uz: "Yangi parol tanlang.",
      "uz-latn": "Yangi parol tanlang.",
      ru: "Выберите новый пароль.",
    },
    heading: {
      en: "Secure your account.",
      uz: "Hisobingizni xavfsiz qiling.",
      "uz-latn": "Hisobingizni xavfsiz qiling.",
      ru: "Защитите свой аккаунт.",
    },
    verifying: {
      en: "Verifying your reset link...",
      uz: "Tiklash havolasi tekshirilmoqda...",
      "uz-latn": "Tiklaş havolasi tekşirilmoqda...",
      ru: "Проверка ссылки для сброса...",
    },
    newPassword: {
      label: {
        en: "New password",
        uz: "Yangi parol",
        "uz-latn": "Yangi parol",
        ru: "Новый пароль",
      },
      placeholder: {
        en: "At least 8 chars, include letter + number",
        uz: "Kamida 8 belgi, harf va raqamdan iborat",
        "uz-latn": "Kamida 8 belgi, harf va raqamdan iborat",
        ru: "Не менее 8 символов, включая букву и цифру",
      },
    },
    confirmPassword: {
      label: {
        en: "Confirm password",
        uz: "Parolni tasdiqlang",
        "uz-latn": "Parolni tasdiqlang",
        ru: "Подтвердите пароль",
      },
      placeholder: {
        en: "Repeat new password",
        uz: "Yangi parolni takrorlang",
        "uz-latn": "Yangi parolni takrorlang",
        ru: "Повторите новый пароль",
      },
    },
    submitButton: {
      en: "Update password",
      uz: "Parolni yangilash",
      "uz-latn": "Parolni yangilaş",
      ru: "Обновить пароль",
    },
    updating: {
      en: "Saving...",
      uz: "Saqlanmoqda...",
      "uz-latn": "Saqlanmoqda...",
      ru: "Сохранение...",
    },
    checkingLink: {
      en: "Checking link...",
      uz: "Havola tekshirilmoqda...",
      "uz-latn": "Havola tekşirilmoqda...",
      ru: "Проверка ссылки...",
    },
    sessionNotice: {
      en: "Your old sessions will be signed out.",
      uz: "Avvalgi barcha faol sessiyalaringiz yopiladi.",
      "uz-latn": "Avvalgi barça faol sessiyalaringiz yopiladi.",
      ru: "Все предыдущие активные сессии будут завершены.",
    },
    loginWithNewPassword: {
      en: "Go to login",
      uz: "Kirish sahifasiga o'tish",
      "uz-latn": "Kiriş sahifasiga ötiş",
      ru: "Перейти ко входу",
    },
  },
};
