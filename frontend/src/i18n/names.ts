// Names that come from data keys (facility types, OSM categories) and the example questions,
// in both languages.
import type { FacilityType, Lang } from '../types'

export const TYPE_NAMES: Record<Lang, Record<FacilityType, string>> = {
  ar: { schools: 'المدارس', health: 'المرافق الصحية', pharmacies: 'الصيدليات', parks: 'الحدائق والملاعب' },
  en: { schools: 'Schools', health: 'Health facilities', pharmacies: 'Pharmacies', parks: 'Parks and playgrounds' },
}

// OpenStreetMap categories (the "subtype" of a facility), e.g. amenity=pharmacy
const SUBTYPE_NAMES: Record<Lang, Record<string, string>> = {
  ar: {
    pharmacy: 'صيدلية', school: 'مدرسة', hospital: 'مستشفى', clinic: 'عيادة', doctors: 'عيادة أطباء',
    centre: 'مركز صحي', park: 'حديقة', playground: 'ملعب أطفال',
  },
  en: {
    pharmacy: 'Pharmacy', school: 'School', hospital: 'Hospital', clinic: 'Clinic', doctors: 'Doctors',
    centre: 'Health centre', park: 'Park', playground: 'Playground',
  },
}

/** An OSM category in the current language (unknown ones are shown as they are). */
export function subtypeName(lang: Lang, subtype?: string | null): string {
  return subtype ? SUBTYPE_NAMES[lang][subtype] ?? subtype : ''
}

// PCBS locality rows give the governorate in Arabic; the 16 English names (pcbs_server/data/governorates.csv)
const GOVERNORATES_EN: Record<string, string> = {
  'جنين': 'Jenin', 'طوباس والأغوار الشمالية': 'Tubas & Northern Valleys', 'طولكرم': 'Tulkarm',
  'نابلس': 'Nablus', 'سلفيت': 'Salfit', 'قلقيلية': 'Qalqiliya', 'رام الله والبيرة': 'Ramallah & Al-Bireh',
  'أريحا والأغوار': 'Jericho & Al-Aghwar', 'بيت لحم': 'Bethlehem', 'الخليل': 'Hebron', 'القدس': 'Jerusalem',
  'شمال غزة': 'North Gaza', 'غزة': 'Gaza', 'دير البلح': 'Deir al-Balah', 'خان يونس': 'Khan Yunis', 'رفح': 'Rafah',
}

/** A governorate's name in the current language (Arabic if no English name is known). */
export function governorateName(lang: Lang, arabic: string): string {
  return lang === 'en' ? GOVERNORATES_EN[arabic] ?? arabic : arabic
}

export const EXAMPLES: Record<Lang, string[]> = {
  ar: [
    'أعطني تقريراً عن رام الله، وحدد المناطق التي تبعد أكثر من كيلومتر عن أقرب مركز صحي',
    'كم عدد الصيدليات في جنين؟',
    'ما أسرع طريق بالسيارة من نابلس إلى رام الله؟',
    'ما هو العدد المتوقع لسكان نابلس في عام 2026؟',
    'أي التجمعين شهد نمواً سكانياً أكبر بين 2017 و2021: رام الله أم البيرة؟',
    'قارن بين رام الله والبيرة من حيث عدد المرافق الصحية لكل 1000 نسمة.',
    'ما هي الارتدادات المطلوبة للبناء في منطقة سكن (أ)؟',
    'ما هي المدارس المسجّلة ضمن 500 متر من هذه النقطة؟',
  ],
  en: [
    'Give me a report on Ramallah and show the areas more than 1 km from the nearest health centre',
    'How many pharmacies are there in Jenin?',
    'What is the fastest driving route from Nablus to Ramallah?',
    'What is the projected population of Nablus in 2026?',
    'Which grew more between 2017 and 2021: Ramallah or Al-Bireh?',
    'Compare Ramallah and Al-Bireh by health facilities per 1,000 residents.',
    'What setbacks are required for building in Residential Zone A?',
    'Which mapped schools are within 500 m of this point?',
  ],
}
