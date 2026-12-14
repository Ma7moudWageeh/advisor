/**
 * AdVisor — Natural Bilingual Localization Dictionary (English & Arabic)
 * Consumer-grade SaaS copy with zero technical/ML jargon and full RTL parity.
 */

export type Locale = "en" | "ar";

export interface TranslationDictionary {
  appName: string;
  appSubtitle: string;
  tagline: string;
  common: {
    connectionError: string;
    copyCaption: string;
    captionCopied: string;
    close: string;
  };
  nav: {
    strategy: string;
    blueprint: string;
    calendar: string;
    feedback: string;
  };
  steps: {
    step1: string;
    step2: string;
    step3: string;
  };
  buttons: {
    generateStrategy: string;
    autoSchedule: string;
    exportIcs: string;
    generateBlueprint: string;
    logFeedback: string;
    viewDetails: string;
    retry: string;
  };
  platforms: {
    instagram: string;
    tiktok: string;
  };
  niches: {
    ecommerce: string;
    b2b_saas: string;
    fitness: string;
    creators: string;
  };
  goals: {
    reach_discovery: string;
    engagement_saves: string;
    audience_loyalty: string;
  };
  goalDescriptions: {
    reach_discovery: string;
    engagement_saves: string;
    audience_loyalty: string;
  };
  formats: {
    reel: string;
    carousel: string;
    static: string;
  };
  brand: {
    hookBadge: string;
    peakMarker: string;
    provenanceNotice: string;
    modelTelemetry: string;
  };
  tooltips: {
    confidence: string;
    floorWarning: string;
  };
  strategy: {
    setupTitle: string;
    setupSubtitle: string;
    platformLabel: string;
    nicheLabel: string;
    goalLabel: string;
    followersLabel: string;
    timezoneLabel: string;
    emptyTitle: string;
    emptySubtitle: string;
    trySamplePlan: string;
    topTimesTitle: string;
    topTimesSubtitle: string;
    bestPeakLabel: string;
    greatWindowLabel: string;
    strongWindowLabel: string;
    formatMixTitle: string;
    formatMixSubtitle: string;
    formatMixTip: string;
    heatmapTitle: string;
    heatmapSubtitle: string;
    heatmapFilterAll: string;
    heatmapLow: string;
    heatmapHigh: string;
    heatmapPeak: string;
    heatmapLevelPeak: string;
    heatmapLevelHigh: string;
    heatmapLevelGood: string;
    heatmapLevelQuiet: string;
    mattersTitle: string;
    mattersSubtitle: string;
    mattersTiming: string;
    mattersTimingDesc: string;
    mattersFormat: string;
    mattersFormatDesc: string;
    mattersHook: string;
    mattersHookDesc: string;
    mattersHashtags: string;
    mattersHashtagsDesc: string;
    mattersNiche: string;
    mattersNicheDesc: string;
    nextStepTitle: string;
    nextStepSubtitle: string;
    writePostsCta: string;
  };
  studio: {
    title: string;
    subtitle: string;
    generatePlanCta: string;
    regeneratePlanCta: string;
    generating: string;
    brandBriefLabel: string;
    brandBriefPlaceholder: string;
    contentLanguageLabel: string;
    postsCountLabel: string;
    postsUnit: string;
    postsReadyProgress: string;
    addToCalendarCta: string;
    scheduleReadyOnly: string;
    edit: string;
    save: string;
    cancel: string;
    rewrite: string;
    rewriting: string;
    markAsReady: string;
    ready: string;
    needsReview: string;
    scheduled: string;
    goalLabel: string;
    hook3s: string;
    scriptSlides: string;
    visualIdea: string;
    cta: string;
    captionAndHashtags: string;
    hashtags: string;
    emptyTitle: string;
    emptySubtitle: string;
    rewritePlaceholder: string;
    whyThisTime: string;
  };
  calendar: {
    title: string;
    subtitle: string;
    gridView: string;
    listView: string;
    allPlatforms: string;
    crossPostBoth: string;
    markReadyToPublish: string;
    readyToPublish: string;
    scheduledStatus: string;
    exportSchedule: string;
    downloadScheduleFile: string;
    copySummary: string;
    copied: string;
    emptyTitle: string;
    emptySubtitle: string;
    goToStudio: string;
    drawerTitle: string;
    dayLabel: string;
    timeLabel: string;
    platformLabel: string;
    noPostsToday: string;
  };
  automation: {
    title: string;
    subtitle: string;
    copyJson: string;
    copied: string;
    downloadJson: string;
    apiSnippet: string;
    headlessActive: string;
    externalQueueReady: string;
  };
}

export const translations: Record<Locale, TranslationDictionary> = {
  en: {
    appName: "AdVisor",
    appSubtitle: "Simple Social Media Planner",
    tagline: "Discover your best posting times, get ready-to-post weekly ideas, and schedule in minutes.",
    common: {
      connectionError: "Couldn't connect right now. Please try again in a moment.",
      copyCaption: "Copy Caption",
      captionCopied: "Copied!",
      close: "Close",
    },
    nav: {
      strategy: "Best Times",
      blueprint: "Content Ideas",
      calendar: "Calendar",
      feedback: "Insights",
    },
    steps: {
      step1: "Best Times",
      step2: "Content Ideas",
      step3: "Calendar",
    },
    buttons: {
      generateStrategy: "Find My Best Times",
      autoSchedule: "Add to My Calendar",
      exportIcs: "Export Calendar",
      generateBlueprint: "Write This Week's Posts",
      logFeedback: "Log Results",
      viewDetails: "View Details",
      retry: "Try Again",
    },
    platforms: {
      instagram: "Instagram",
      tiktok: "TikTok",
    },
    niches: {
      ecommerce: "E-Commerce & Online Shop",
      b2b_saas: "B2B & Software",
      fitness: "Fitness & Wellness",
      creators: "Creators & Personal Brand",
    },
    goals: {
      reach_discovery: "Grow Reach & Views",
      engagement_saves: "Get More Saves",
      audience_loyalty: "Boost Comments & Shares",
    },
    goalDescriptions: {
      reach_discovery: "Get discovered by new people and maximize views on every post.",
      engagement_saves: "Create helpful, bookmark-worthy content your audience comes back to.",
      audience_loyalty: "Spark real conversations, replies, and shares with your community.",
    },
    formats: {
      reel: "Reel",
      carousel: "Carousel",
      static: "Post",
    },
    brand: {
      hookBadge: "Opening Hook (First 3s)",
      peakMarker: "Best Peak Slot",
      provenanceNotice: "Audience Insights",
      modelTelemetry: "Planner Summary",
    },
    tooltips: {
      confidence: "Based on when your audience is most active and engaged.",
      floorWarning: "Keeping a healthy mix of formats helps your account stay fresh.",
    },
    strategy: {
      setupTitle: "Find Your Best Times to Post",
      setupSubtitle: "Tell us about your account and weekly goal to see when your audience is most active.",
      platformLabel: "Platform",
      nicheLabel: "Niche / Industry",
      goalLabel: "Weekly Goal",
      followersLabel: "Followers",
      timezoneLabel: "Audience Timezone",
      emptyTitle: "Ready to Plan Your Best Week?",
      emptySubtitle: "Choose your platform, niche, and weekly goal above, then click Find My Best Times to get your personalized weekly posting plan.",
      trySamplePlan: "Preview a Sample Plan",
      topTimesTitle: "Top 5 Best Times to Post",
      topTimesSubtitle: "Your strongest publishing windows for the week ahead.",
      bestPeakLabel: "Best Peak Slot",
      greatWindowLabel: "High Activity",
      strongWindowLabel: "Strong Window",
      formatMixTitle: "Recommended Format Mix",
      formatMixSubtitle: "The ideal weekly balance for your account and goal.",
      formatMixTip: "Mixing Reels, Carousels, and Static Posts keeps your feed fresh and helps you reach more people consistently.",
      heatmapTitle: "Weekly Activity Heatmap",
      heatmapSubtitle: "Darker blocks show when your audience is most active. Hover any hour to explore.",
      heatmapFilterAll: "All Formats",
      heatmapLow: "Quiet",
      heatmapHigh: "Very Active",
      heatmapPeak: "Best Peak Time",
      heatmapLevelPeak: "Best peak engagement window",
      heatmapLevelHigh: "High engagement window",
      heatmapLevelGood: "Good activity window",
      heatmapLevelQuiet: "Quieter hour",
      mattersTitle: "What Matters Most for Your Goal",
      mattersSubtitle: "Where to focus your creative energy this week for the biggest impact.",
      mattersTiming: "Posting Time",
      mattersTimingDesc: "Publishing when your followers are actively scrolling",
      mattersFormat: "Content Format",
      mattersFormatDesc: "Choosing the right mix of Reels, Carousels, and Posts",
      mattersHook: "First 3-Second Hook",
      mattersHookDesc: "Grabbing attention immediately in the opening line",
      mattersHashtags: "Caption & Hashtags",
      mattersHashtagsDesc: "Clear captions with focused, relevant hashtags",
      mattersNiche: "Account Niche",
      mattersNicheDesc: "Tailoring topics to what your specific audience loves",
      nextStepTitle: "Turn These Best Times Into Ready-to-Post Content",
      nextStepSubtitle: "We'll write a full week of scroll-stopping hooks, scripts, captions, and hashtags tailored to your best slots.",
      writePostsCta: "Write This Week's Posts",
    },
    studio: {
      title: "Content Ideas for Your Week",
      subtitle: "Review your weekly posts, tweak any line inline, ask for a fresh rewrite, and mark your favorites as ready.",
      generatePlanCta: "Generate Posts",
      regeneratePlanCta: "Regenerate All",
      generating: "Writing your posts...",
      brandBriefLabel: "What are you promoting or talking about this week? (Optional)",
      brandBriefPlaceholder: "e.g. Launching our new summer collection, sharing quick tips in a friendly tone...",
      contentLanguageLabel: "Post Language",
      postsCountLabel: "Number of Posts",
      postsUnit: "posts",
      postsReadyProgress: "posts ready",
      addToCalendarCta: "Add to My Calendar",
      scheduleReadyOnly: "Add Ready Posts",
      edit: "Edit",
      save: "Save",
      cancel: "Cancel",
      rewrite: "Rewrite",
      rewriting: "Rewriting...",
      markAsReady: "Mark as Ready",
      ready: "Ready",
      needsReview: "Needs Review",
      scheduled: "Scheduled",
      goalLabel: "Goal",
      hook3s: "Opening Hook (First 3s)",
      scriptSlides: "Script / Slides",
      visualIdea: "Visual Idea",
      cta: "Call to Action",
      captionAndHashtags: "Caption & Hashtags",
      hashtags: "Hashtags",
      emptyTitle: "Let's Write Your Week's Posts",
      emptySubtitle: "Add an optional note about what you're promoting this week and click Generate Posts to get ready-to-edit ideas.",
      rewritePlaceholder: "Optional note (e.g. Make it shorter or funnier)...",
      whyThisTime: "Suggested for this peak time",
    },
    calendar: {
      title: "Content Calendar",
      subtitle: "Your weekly publishing plan at a glance. Click any post to read, reschedule, or cross-post.",
      gridView: "Calendar",
      listView: "List",
      allPlatforms: "All",
      crossPostBoth: "Both (Instagram + TikTok)",
      markReadyToPublish: "Mark Ready to Publish",
      readyToPublish: "Ready to Publish",
      scheduledStatus: "Scheduled",
      exportSchedule: "Export Schedule",
      downloadScheduleFile: "Download Schedule (.json)",
      copySummary: "Copy Text Summary",
      copied: "Copied!",
      emptyTitle: "Your Calendar Is Open",
      emptySubtitle: "Head to Content Ideas to review your weekly posts and add them to your calendar in one click.",
      goToStudio: "Go to Content Ideas",
      drawerTitle: "Scheduled Post",
      dayLabel: "Posting Day",
      timeLabel: "Posting Time",
      platformLabel: "Publish On",
      noPostsToday: "No posts",
    },
    automation: {
      title: "Export Schedule",
      subtitle: "Download your weekly publishing plan.",
      copyJson: "Copy Schedule",
      copied: "Copied!",
      downloadJson: "Download Schedule (.json)",
      apiSnippet: "Integration",
      headlessActive: "Active",
      externalQueueReady: "Ready",
    },
  },
  ar: {
    appName: "أدفايزر",
    appSubtitle: "مخطط محتوى السوشيال ميديا",
    tagline: "اكتشف أفضل أوقات النشر، واحصل على أفكار وبوستات جاهزة لأسبوعك، وجدولها في دقائق.",
    common: {
      connectionError: "تعذر الاتصال حالياً. يرجى المحاولة مرة أخرى بعد لحظات.",
      copyCaption: "نسخ الكابشن",
      captionCopied: "تم النسخ!",
      close: "إغلاق",
    },
    nav: {
      strategy: "أفضل الأوقات",
      blueprint: "أفكار المحتوى",
      calendar: "جدول النشر",
      feedback: "الأداء",
    },
    steps: {
      step1: "أفضل الأوقات",
      step2: "أفكار المحتوى",
      step3: "جدول النشر",
    },
    buttons: {
      generateStrategy: "اكتشف أفضل أوقات النشر",
      autoSchedule: "جدولهم في الكاليندر",
      exportIcs: "تصدير الجدول",
      generateBlueprint: "اكتبلي بوستات الأسبوع",
      logFeedback: "تسجيل النتائج",
      viewDetails: "عرض التفاصيل",
      retry: "إعادة المحاولة",
    },
    platforms: {
      instagram: "إنستغرام",
      tiktok: "تيك توك",
    },
    niches: {
      ecommerce: "التجارة الإلكترونية والمتاجر",
      b2b_saas: "الشركات والخدمات الرقمية",
      fitness: "اللياقة البدنية والصحة",
      creators: "صناع المحتوى والعلامات الشخصية",
    },
    goals: {
      reach_discovery: "زيادة الوصول والمشاهدات",
      engagement_saves: "زيادة الحفظ والتفاعل",
      audience_loyalty: "تعزيز التعليقات والمشاركات",
    },
    goalDescriptions: {
      reach_discovery: "الوصول لجمهور جديد وزيادة عدد المشاهدات على كل منشور.",
      engagement_saves: "تقديم محتوى عملي يحفظه جمهورك ويرجع له لاحقاً.",
      audience_loyalty: "فتح نقاشات حقيقية وتشجيع التعليقات والمشاركات.",
    },
    formats: {
      reel: "ريلز",
      carousel: "كاروسيل",
      static: "بوست ثابت",
    },
    brand: {
      hookBadge: "الجملة الافتتاحية (أول 3 ثواني)",
      peakMarker: "أفضل وقت ذروة",
      provenanceNotice: "تحليل الجمهور",
      modelTelemetry: "ملخص الخطة",
    },
    tooltips: {
      confidence: "مبني على أوقات ذروة نشاط وتفاعل جمهورك.",
      floorWarning: "التنويع بين أشكال المحتوى يحافظ على حيوية حسابك طوال الأسبوع.",
    },
    strategy: {
      setupTitle: "اكتشف أفضل أوقات النشر لحسابك",
      setupSubtitle: "اختر المنصة ومجال حسابك وهدفك هذا الأسبوع لتعرف متى يكون جمهورك في قمة نشاطه.",
      platformLabel: "المنصة",
      nicheLabel: "المجال / النشاط",
      goalLabel: "هدفك هذا الأسبوع",
      followersLabel: "عدد المتابعين",
      timezoneLabel: "توقيت الجمهور",
      emptyTitle: "جاهز تخطط لأفضل أسبوع نشر؟",
      emptySubtitle: "اختر المنصة والمجال والهدف بالأعلى ثم اضغط «اكتشف أفضل أوقات النشر» لتظهر لك أفضل المواعيد وتوزيع المحتوى.",
      trySamplePlan: "معاينة خطة تجريبية",
      topTimesTitle: "أفضل ٥ أوقات للنشر هذا الأسبوع",
      topTimesSubtitle: "أقوى المواعيد المقترحة لتحقيق أعلى تفاعل من جمهورك.",
      bestPeakLabel: "أفضل وقت ذروة",
      greatWindowLabel: "تفاعل مرتفع",
      strongWindowLabel: "توقيت ممتاز",
      formatMixTitle: "توزيع أنواع المحتوى المقترح",
      formatMixSubtitle: "التوازن المثالي بين الريلز والكاروسيل والبوستات الثابتة لأسبوعك.",
      formatMixTip: "التنويع بين الريلز والكاروسيل والبوستات الثابتة يمنع ملل الجمهور ويزيد فرص انتشار حسابك.",
      heatmapTitle: "خريطة نشاط الجمهور الأسبوعية",
      heatmapSubtitle: "المربعات الأغمق تعني تفاعلاً أعلى. مرر المؤشر فوق أي ساعة لمعرفة التفاصيل.",
      heatmapFilterAll: "الكل",
      heatmapLow: "هادئ",
      heatmapHigh: "نشاط عالٍ",
      heatmapPeak: "أفضل وقت",
      heatmapLevelPeak: "أعلى وقت تفاعل في الأسبوع",
      heatmapLevelHigh: "وقت تفاعل مرتفع",
      heatmapLevelGood: "توقيت جيد للنشر",
      heatmapLevelQuiet: "وقت هادئ نسبياً",
      mattersTitle: "العوامل الأهم لنجاح هدفك",
      mattersSubtitle: "أين تركز مجهودك هذا الأسبوع لتحقيق أفضل نتيجة ممكنة.",
      mattersTiming: "توقيت النشر",
      mattersTimingDesc: "النشر في الساعات التي يتصفح فيها جمهورك فعلياً",
      mattersFormat: "نوع المحتوى",
      mattersFormatDesc: "اختيار التوازن المناسب بين الريلز والكاروسيل والبوستات",
      mattersHook: "الجملة الافتتاحية (أول 3 ثواني)",
      mattersHookDesc: "جذب الانتباه فوراً من أول سطر أو مشهد",
      mattersHashtags: "الكابشن والهاشتاجات",
      mattersHashtagsDesc: "كتابة نص واضح مع هاشتاجات دقيقة ومناسبة",
      mattersNiche: "مجال الحساب",
      mattersNicheDesc: "اختيار مواضيع تهم جمهورك المستهدف مباشرة",
      nextStepTitle: "حوّل هذه الأوقات إلى بوستات جاهزة للنشر",
      nextStepSubtitle: "سنكتب لك خطة أسبوع كامل بجمل افتتاحية جذابة وسيناريوهات وكابشن وهاشتاجات مناسبة لأوقات ذروتك.",
      writePostsCta: "اكتبلي بوستات الأسبوع",
    },
    studio: {
      title: "أفكار ومحتوى الأسبوع",
      subtitle: "راجع البوستات المقترحة، عدّل أي سطر مباشرة، اطلب إعادة صياغة، وحدد الجاهز للنشر.",
      generatePlanCta: "اكتبلي البوستات",
      regeneratePlanCta: "إعادة كتابة الكل",
      generating: "جارٍ كتابة بوستات الأسبوع...",
      brandBriefLabel: "عن إيه بتتكلم أو إيه العرض اللي بتسوقله الأسبوع ده؟ (اختياري)",
      brandBriefPlaceholder: "مثال: إطلاق كولكشن الصيف الجديد بأسلوب بسيط وودود...",
      contentLanguageLabel: "لغة البوستات",
      postsCountLabel: "عدد البوستات",
      postsUnit: "بوستات",
      postsReadyProgress: "بوستات جاهزة",
      addToCalendarCta: "جدولهم في الكاليندر",
      scheduleReadyOnly: "جدولة الجاهز فقط",
      edit: "تعديل",
      save: "حفظ",
      cancel: "إلغاء",
      rewrite: "إعادة صياغة",
      rewriting: "جارٍ إعادة الصياغة...",
      markAsReady: "تحديد كجاهز",
      ready: "جاهز للنشر",
      needsReview: "بانتظار المراجعة",
      scheduled: "مجدول",
      goalLabel: "الهدف",
      hook3s: "الجملة الافتتاحية (أول 3 ثواني)",
      scriptSlides: "السيناريو / الشرائح",
      visualIdea: "فكرة التصميم",
      cta: "الدعوة لاتخاذ إجراء",
      captionAndHashtags: "الكابشن والهاشتاجات",
      hashtags: "الهاشتاجات",
      emptyTitle: "جاهز نكتبلك بوستات الأسبوع؟",
      emptySubtitle: "أضف ملاحظة سريعة عن عرضك أو موضوعك هذا الأسبوع واضغط «اكتبلي البوستات» للحصول على محتوى جاهز للتعديل.",
      rewritePlaceholder: "ملاحظة اختيارية (مثال: خليها أقصر أو ألطف)...",
      whyThisTime: "مقترح لوقت الذروة هذا",
    },
    calendar: {
      title: "جدول النشر الأسبوعي",
      subtitle: "نظرة واضحة على بوستات الأسبوع. اضغط على أي بوست لقراءته أو تعديل موعده أو المنصة.",
      gridView: "التقويم",
      listView: "قائمة",
      allPlatforms: "الكل",
      crossPostBoth: "كلاهما (إنستغرام + تيك توك)",
      markReadyToPublish: "تحديد كجاهز للنشر",
      readyToPublish: "جاهز للنشر",
      scheduledStatus: "مجدول",
      exportSchedule: "تصدير الجدول",
      downloadScheduleFile: "تحميل ملف الجدول (.json)",
      copySummary: "نسخ ملخص الجدول",
      copied: "تم النسخ!",
      emptyTitle: "جدول النشر فارغ حالياً",
      emptySubtitle: "انتقل إلى «أفكار المحتوى» لمراجعة بوستات الأسبوع وإضافتها للجدول بضغطة واحدة.",
      goToStudio: "الذهاب لأفكار المحتوى",
      drawerTitle: "تفاصيل البوست المجدول",
      dayLabel: "يوم النشر",
      timeLabel: "وقت النشر",
      platformLabel: "النشر على",
      noPostsToday: "لا توجد بوستات",
    },
    automation: {
      title: "تصدير الجدول",
      subtitle: "حمّل خطة النشر الأسبوعية.",
      copyJson: "نسخ الجدول",
      copied: "تم النسخ!",
      downloadJson: "تحميل الجدول (.json)",
      apiSnippet: "ربط خارجي",
      headlessActive: "نشط",
      externalQueueReady: "جاهز",
    },
  },
};
