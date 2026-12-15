import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type Lang = "en" | "te" | "hi";
export const LANGS: { id: Lang; label: string; speech: string }[] = [
  { id: "te", label: "తెలుగు", speech: "te-IN" },
  { id: "hi", label: "हिन्दी", speech: "hi-IN" },
  { id: "en", label: "English", speech: "en-IN" },
];

// Every word the app shows, in three languages. NOTE: Telugu and Hindi must be checked by a fluent speaker.
const TEXT = {
  en: {
    crop_tomato: "Tomato", crop_potato: "Potato", crop_pepper: "Capsicum",
    navDiagnose: "Diagnose", navAsk: "Ask", navHistory: "History", navExpert: "Expert desk", navReport: "Model report",
    tagline: "Crop health advisor",
    diagnoseTitle: "Check a leaf",
    diagnoseLead: "Take a photo of one leaf. AgriSaarthi finds the crop and the disease by itself.",
    takePhoto: "Take photo", choosePhoto: "Choose from gallery", dropHint: "or drop a photo here",
    photoTips: "One leaf, in daylight, filling most of the picture. Tomato, potato and capsicum.",
    town: "Your town or village", townHint: "Optional. Used only for the weather.",
    check: "Check this leaf", checking: "Looking at the leaf…", another: "Check another leaf",
    sure: "Confidence", needed: "Needed for advice",
    statusOk: "Diagnosis", statusUncertain: "Not sure", statusOther: "Not supported",
    uncertainTitle: "The app is not sure about this photo",
    uncertainBody: "To keep your crop safe, no treatment is suggested. Try a clearer photo of one leaf, or ask an expert.",
    otherTitle: "This does not look like a supported leaf",
    otherBody: "AgriSaarthi knows 15 tomato, potato and capsicum conditions. This photo is not one of them, or it is not a leaf.",
    couldBe: "It could also be",
    photo: "Your photo", heatmap: "Where the model looked", slide: "Drag to compare",
    severity: "Affected leaf area", mild: "Mild", moderate: "Moderate", severe: "Severe",
    severityNote: "A rough estimate from leaf colour.",
    whatToDo: "What to do", listen: "Listen", stop: "Stop", noVoice: "No voice for this language on this device.",
    weather: "Weather", basedOn: "Based on", writtenBy: "Written by", prewritten: "ready-made advice (no AI model was available)",
    askAbout: "Ask a question about this",
    expertTitle: "Ask an expert", expertNote: "Anything the expert should know? (optional)", send: "Send to expert",
    sent: "Sent. Request number", call: "Kisan Call Centre 1800-180-1551",
    disclaimer: "First guidance only. It does not replace an agriculture expert.",
    askTitle: "Ask about your crop", askLead: "Answers come only from trusted government and university guides, with sources.",
    askPlaceholder: "Type your question…", askSend: "Ask", thinking: "Searching the guides…",
    askAboutDisease: "About", clear: "Clear",
    suggestions: ["How do I stop leaf curl virus in tomato?", "Which potato varieties resist late blight?", "Is it safe to spray before rain?"],
    notFound: "I could not find this in the trusted guides.", sources: "Sources",
    historyTitle: "Past diagnoses", historyEmpty: "No diagnoses yet. Check a leaf to start.",
    waiting: "Waiting for expert", answered: "Expert answered",
    expertDeskTitle: "Expert desk", expertDeskLead: "Uncertain cases sent by farmers. Reply with your advice.",
    deskEmpty: "No requests.", reply: "Your reply", sendReply: "Send reply", farmerNote: "Farmer's note",
    modelGuess: "Model's guess", all: "All",
    reportTitle: "Model report", reportLead: "Measured on photos the model never saw while learning.",
    errPhoto: "Please add a photo first.", errServer: "Something went wrong. Please try again.",
    not_a_photo: "This file is not a photo.", photo_too_big: "This photo is larger than 10 MB.",
  },
  te: {
    crop_tomato: "టమాటా", crop_potato: "బంగాళాదుంప", crop_pepper: "క్యాప్సికం",
    navDiagnose: "పరీక్ష", navAsk: "ప్రశ్నలు", navHistory: "చరిత్ర", navExpert: "నిపుణుల డెస్క్", navReport: "మోడల్ నివేదిక",
    tagline: "పంట ఆరోగ్య సలహాదారు",
    diagnoseTitle: "ఆకును పరీక్షించండి",
    diagnoseLead: "ఒక ఆకు ఫోటో తీయండి. పంట, తెగులు రెండింటినీ అగ్రిసారథి స్వయంగా గుర్తిస్తుంది.",
    takePhoto: "ఫోటో తీయండి", choosePhoto: "గ్యాలరీ నుండి ఎంచుకోండి", dropHint: "లేదా ఫోటోను ఇక్కడ వదలండి",
    photoTips: "పగటి వెలుతురులో, ఒకే ఆకు ఫోటో నిండా కనిపించేలా. టమాటా, బంగాళాదుంప, క్యాప్సికం.",
    town: "మీ ఊరు లేదా గ్రామం", townHint: "ఐచ్ఛికం. వాతావరణం కోసం మాత్రమే.",
    check: "ఈ ఆకును పరీక్షించండి", checking: "ఆకును పరిశీలిస్తోంది…", another: "మరో ఆకును పరీక్షించండి",
    sure: "నమ్మకం", needed: "సలహాకు అవసరం",
    statusOk: "నిర్ధారణ", statusUncertain: "ఖచ్చితంగా లేదు", statusOther: "మద్దతు లేదు",
    uncertainTitle: "ఈ ఫోటో గురించి యాప్‌కు ఖచ్చితంగా తెలియడం లేదు",
    uncertainBody: "మీ పంట భద్రత కోసం ఇప్పుడు చికిత్స సూచించడం లేదు. ఒక ఆకు స్పష్టమైన ఫోటో మళ్లీ తీయండి, లేదా నిపుణుడిని అడగండి.",
    otherTitle: "ఇది మద్దతు ఉన్న ఆకులా కనిపించడం లేదు",
    otherBody: "అగ్రిసారథికి టమాటా, బంగాళాదుంప, క్యాప్సికంలలో 15 సమస్యలు తెలుసు. ఈ ఫోటో వాటిలో ఒకటి కాదు, లేదా ఇది ఆకు కాదు.",
    couldBe: "ఇది కూడా కావచ్చు",
    photo: "మీ ఫోటో", heatmap: "మోడల్ గమనించిన భాగం", slide: "పోల్చడానికి లాగండి",
    severity: "తెగులు సోకిన ఆకు భాగం", mild: "తక్కువ", moderate: "మధ్యస్థం", severe: "ఎక్కువ",
    severityNote: "ఆకు రంగు ఆధారంగా వేసిన అంచనా.",
    whatToDo: "ఏమి చేయాలి", listen: "వినండి", stop: "ఆపండి", noVoice: "ఈ పరికరంలో ఈ భాషకు వాయిస్ లేదు.",
    weather: "వాతావరణం", basedOn: "ఆధారం", writtenBy: "రాసినది", prewritten: "ముందుగా రాసిన సలహా (AI మోడల్ అందుబాటులో లేదు)",
    askAbout: "దీని గురించి ప్రశ్న అడగండి",
    expertTitle: "నిపుణుడిని అడగండి", expertNote: "నిపుణుడు తెలుసుకోవాల్సినది ఏదైనా ఉందా? (ఐచ్ఛికం)", send: "నిపుణుడికి పంపండి",
    sent: "పంపబడింది. అభ్యర్థన సంఖ్య", call: "కిసాన్ కాల్ సెంటర్ 1800-180-1551",
    disclaimer: "ఇది ప్రాథమిక సలహా మాత్రమే. వ్యవసాయ నిపుణుడికి ప్రత్యామ్నాయం కాదు.",
    askTitle: "మీ పంట గురించి అడగండి", askLead: "సమాధానాలు నమ్మకమైన ప్రభుత్వ, విశ్వవిద్యాలయ మార్గదర్శకాల నుండి మాత్రమే, ఆధారాలతో.",
    askPlaceholder: "మీ ప్రశ్న టైప్ చేయండి…", askSend: "అడగండి", thinking: "మార్గదర్శకాలలో వెతుకుతోంది…",
    askAboutDisease: "విషయం", clear: "తీసివేయండి",
    suggestions: ["టమాటాలో ఆకు ముడత వైరస్‌ను ఎలా ఆపాలి?", "ఏ బంగాళాదుంప రకాలు ఆకుమాడు తెగులును తట్టుకుంటాయి?", "వర్షం ముందు పిచికారీ చేయవచ్చా?"],
    notFound: "నమ్మకమైన మార్గదర్శకాలలో ఇది దొరకలేదు.", sources: "ఆధారాలు",
    historyTitle: "గత పరీక్షలు", historyEmpty: "ఇంకా పరీక్షలు లేవు. ప్రారంభించడానికి ఒక ఆకును పరీక్షించండి.",
    waiting: "నిపుణుడి కోసం వేచి ఉంది", answered: "నిపుణుడు సమాధానం ఇచ్చారు",
    expertDeskTitle: "నిపుణుల డెస్క్", expertDeskLead: "రైతులు పంపిన అనిశ్చిత కేసులు. మీ సలహాతో సమాధానం ఇవ్వండి.",
    deskEmpty: "అభ్యర్థనలు లేవు.", reply: "మీ సమాధానం", sendReply: "సమాధానం పంపండి", farmerNote: "రైతు గమనిక",
    modelGuess: "మోడల్ అంచనా", all: "అన్నీ",
    reportTitle: "మోడల్ నివేదిక", reportLead: "మోడల్ నేర్చుకునేటప్పుడు ఎప్పుడూ చూడని ఫోటోలపై కొలిచింది.",
    errPhoto: "ముందుగా ఫోటో పెట్టండి.", errServer: "ఏదో పొరపాటు జరిగింది. మళ్లీ ప్రయత్నించండి.",
    not_a_photo: "ఈ ఫైల్ ఫోటో కాదు.", photo_too_big: "ఈ ఫోటో 10 MB కంటే పెద్దది.",
  },
  hi: {
    crop_tomato: "टमाटर", crop_potato: "आलू", crop_pepper: "शिमला मिर्च",
    navDiagnose: "जांच", navAsk: "सवाल", navHistory: "इतिहास", navExpert: "विशेषज्ञ डेस्क", navReport: "मॉडल रिपोर्ट",
    tagline: "फसल स्वास्थ्य सलाहकार",
    diagnoseTitle: "पत्ती की जांच करें",
    diagnoseLead: "एक पत्ती की फोटो लें। एग्रीसारथी फसल और रोग दोनों खुद पहचानता है।",
    takePhoto: "फोटो लें", choosePhoto: "गैलरी से चुनें", dropHint: "या फोटो यहां छोड़ें",
    photoTips: "दिन की रोशनी में, एक ही पत्ती पूरी फोटो में दिखे। टमाटर, आलू और शिमला मिर्च।",
    town: "आपका शहर या गांव", townHint: "वैकल्पिक। केवल मौसम के लिए।",
    check: "इस पत्ती की जांच करें", checking: "पत्ती देखी जा रही है…", another: "दूसरी पत्ती की जांच करें",
    sure: "भरोसा", needed: "सलाह के लिए जरूरी",
    statusOk: "निदान", statusUncertain: "पक्का नहीं", statusOther: "समर्थित नहीं",
    uncertainTitle: "ऐप को इस फोटो के बारे में पक्का नहीं पता",
    uncertainBody: "आपकी फसल की सुरक्षा के लिए अभी कोई उपचार नहीं बताया गया है। एक पत्ती की साफ फोटो फिर से लें, या विशेषज्ञ से पूछें।",
    otherTitle: "यह समर्थित पत्ती जैसी नहीं लगती",
    otherBody: "एग्रीसारथी टमाटर, आलू और शिमला मिर्च की 15 समस्याएं जानता है। यह फोटो उनमें से नहीं है, या यह पत्ती नहीं है।",
    couldBe: "यह भी हो सकता है",
    photo: "आपकी फोटो", heatmap: "मॉडल ने कहां देखा", slide: "तुलना के लिए खींचें",
    severity: "प्रभावित पत्ती का हिस्सा", mild: "कम", moderate: "मध्यम", severe: "गंभीर",
    severityNote: "पत्ती के रंग से लगाया गया अनुमान।",
    whatToDo: "क्या करें", listen: "सुनें", stop: "रोकें", noVoice: "इस डिवाइस में इस भाषा की आवाज नहीं है।",
    weather: "मौसम", basedOn: "आधार", writtenBy: "लिखा", prewritten: "पहले से लिखी सलाह (AI मॉडल उपलब्ध नहीं था)",
    askAbout: "इसके बारे में सवाल पूछें",
    expertTitle: "विशेषज्ञ से पूछें", expertNote: "विशेषज्ञ को कुछ बताना है? (वैकल्पिक)", send: "विशेषज्ञ को भेजें",
    sent: "भेज दिया। अनुरोध संख्या", call: "किसान कॉल सेंटर 1800-180-1551",
    disclaimer: "यह केवल शुरुआती सलाह है। यह कृषि विशेषज्ञ का विकल्प नहीं है।",
    askTitle: "अपनी फसल के बारे में पूछें", askLead: "जवाब केवल भरोसेमंद सरकारी और विश्वविद्यालय गाइड से, स्रोत के साथ।",
    askPlaceholder: "अपना सवाल लिखें…", askSend: "पूछें", thinking: "गाइड में खोज रहा है…",
    askAboutDisease: "विषय", clear: "हटाएं",
    suggestions: ["टमाटर में पत्ती मरोड़ वायरस कैसे रोकें?", "कौन सी आलू किस्में पछेती झुलसा सहती हैं?", "क्या बारिश से पहले छिड़काव ठीक है?"],
    notFound: "भरोसेमंद गाइड में यह नहीं मिला।", sources: "स्रोत",
    historyTitle: "पिछली जांच", historyEmpty: "अभी कोई जांच नहीं। शुरू करने के लिए पत्ती की जांच करें।",
    waiting: "विशेषज्ञ का इंतजार", answered: "विशेषज्ञ ने जवाब दिया",
    expertDeskTitle: "विशेषज्ञ डेस्क", expertDeskLead: "किसानों के भेजे अनिश्चित मामले। अपनी सलाह से जवाब दें।",
    deskEmpty: "कोई अनुरोध नहीं।", reply: "आपका जवाब", sendReply: "जवाब भेजें", farmerNote: "किसान की बात",
    modelGuess: "मॉडल का अनुमान", all: "सभी",
    reportTitle: "मॉडल रिपोर्ट", reportLead: "उन फोटो पर मापा गया जो मॉडल ने सीखते समय कभी नहीं देखीं।",
    errPhoto: "पहले फोटो डालें।", errServer: "कुछ गड़बड़ हुई। फिर से कोशिश करें।",
    not_a_photo: "यह फाइल फोटो नहीं है।", photo_too_big: "यह फोटो 10 MB से बड़ी है।",
  },
} as const;

export type TextKey = keyof (typeof TEXT)["en"];

type Ctx = { lang: Lang; setLang: (l: Lang) => void; t: <K extends TextKey>(k: K) => (typeof TEXT)["en"][K] };
const LanguageContext = createContext<Ctx | null>(null);

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem("lang") as Lang) || "te");
  useEffect(() => {
    localStorage.setItem("lang", lang);
    document.documentElement.lang = lang;
  }, [lang]);
  const t = <K extends TextKey>(k: K) => (TEXT[lang][k] ?? TEXT.en[k]) as (typeof TEXT)["en"][K];
  return <LanguageContext.Provider value={{ lang, setLang, t }}>{children}</LanguageContext.Provider>;
}

export function useLang() {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error("useLang outside LanguageProvider");
  return ctx;
}
