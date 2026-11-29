// Site language. English by default; EN and УКР are always offered, the third language is the
// one of the airport's country (SK, DE, PL — `lang` in /api/v1/airports). The language never
// changes by itself: the passenger's choice is kept in localStorage and changes only on a click.
// The chosen language is used for the whole interface and for the chat answers.
import { TABS } from './i18n-tabs.js';

export const LANGS = ['uk', 'en', 'sk', 'de', 'pl'];
const BASE = ['uk', 'en'];
const LABEL = { uk: 'УКР', en: 'EN', sk: 'SK', de: 'DE', pl: 'PL' };
const LOCALE = { uk: 'uk-UA', en: 'en-GB', sk: 'sk-SK', de: 'de-AT', pl: 'pl-PL' };

// key: [uk, en, sk, de, pl]. Values with markup are only used through data-t-html (our own text).
export const DICT = {
  // ---- shared
  'logo.tag': ['Аеропорт, який відповідає', 'The airport that answers', 'Letisko, ktoré odpovedá', 'Der Flughafen, der antwortet', 'Lotnisko, które odpowiada'],
  'lang.aria': ['Мова сайту', 'Site language', 'Jazyk stránky', 'Sprache der Website', 'Język strony'],
  'search.btn': ['Знайти', 'Search', 'Hľadať', 'Suchen', 'Szukaj'],
  'search.busy': ['Шукаємо…', 'Searching…', 'Hľadáme…', 'Wird gesucht…', 'Szukamy…'],
  'flight.ph': ['напр. W46158', 'e.g. W46158', 'napr. W46158', 'z. B. W46158', 'np. W46158'],
  'nav.how': ['Як це працює', 'How it works', 'Ako to funguje', 'So funktioniert es', 'Jak to działa'],
  'nav.airports': ['Аеропорти', 'Airports', 'Letiská', 'Flughäfen', 'Lotniska'],
  'nav.trust': ['Довіра до даних', 'Trusted data', 'Dôvera v dáta', 'Vertrauen in Daten', 'Zaufanie do danych'],
  'nav.cta': ['Для аеропортів', 'For airports', 'Pre letiská', 'Für Flughäfen', 'Dla lotnisk'],
  'hackathon': ['Хакатон «Ask the Airport» · дані рейсів:', 'Hackathon “Ask the Airport” · flight data:', 'Hackathon „Ask the Airport“ · údaje o letoch:', 'Hackathon „Ask the Airport“ · Flugdaten:', 'Hackathon „Ask the Airport” · dane o lotach:'],
  'ask.anything': ['Запитайте що завгодно…', 'Ask anything…', 'Opýtajte sa na čokoľvek…', 'Fragen Sie, was Sie möchten…', 'Zapytaj o cokolwiek…'],
  'country.SK': ['Словаччина', 'Slovakia', 'Slovensko', 'Slowakei', 'Słowacja'],
  'country.AT': ['Австрія', 'Austria', 'Rakúsko', 'Österreich', 'Austria'],
  'country.PL': ['Польща', 'Poland', 'Poľsko', 'Polen', 'Polska'],
  'apname.KSC': ['Міжнародний аеропорт Košice', 'Košice International Airport', 'Medzinárodné letisko Košice', 'Internationaler Flughafen Košice', 'Międzynarodowy port lotniczy Koszyce'],
  'apname.BTS': ['Аеропорт M. R. Štefánik', 'M. R. Štefánik Airport', 'Letisko M. R. Štefánika', 'Flughafen M. R. Štefánik', 'Port lotniczy M. R. Štefánika'],
  'apname.VIE': ['Vienna International', 'Vienna International Airport', 'Medzinárodné letisko Viedeň', 'Flughafen Wien', 'Międzynarodowy port lotniczy Wiedeń'],
  'apname.KRK': ['Kraków Airport', 'Kraków Airport', 'Letisko Krakov', 'Flughafen Krakau', 'Kraków Airport'],

  // ---- landing (index.html, home.js)
  'home.title': ['FlyAsk — аеропорт, який відповідає', 'FlyAsk — the airport that answers', 'FlyAsk — letisko, ktoré odpovedá', 'FlyAsk — der Flughafen, der antwortet', 'FlyAsk — lotnisko, które odpowiada'],
  'hero.pill': ['<b>AI</b> Помічник пасажира в аеропорту', '<b>AI</b> Passenger assistant at the airport', '<b>AI</b> Asistent cestujúceho na letisku', '<b>KI</b> Assistent für Fluggäste am Flughafen', '<b>AI</b> Asystent pasażera na lotnisku'],
  'hero.h1': ['Аеропорт, який<br><em>відповідає</em> на ваші питання', 'The airport that<br><em>answers</em> your questions', 'Letisko, ktoré<br><em>odpovedá</em> na vaše otázky', 'Der Flughafen, der<br>Ihre Fragen <em>beantwortet</em>', 'Lotnisko, które<br><em>odpowiada</em> na Twoje pytania'],
  'hero.lead': [
    'Де аптека, що можна брати в ручну поклажу, коли посадка і що робити, якщо рейс скасували — коротко, вашою мовою і завжди з джерелом.',
    'Where the pharmacy is, what you can take in hand luggage, when boarding starts and what to do if your flight is cancelled — short, in your language and always with a source.',
    'Kde je lekáreň, čo si môžete vziať do príručnej batožiny, kedy je nástup a čo robiť, ak let zrušili — stručne, vo vašom jazyku a vždy so zdrojom.',
    'Wo die Apotheke ist, was ins Handgepäck darf, wann das Boarding beginnt und was zu tun ist, wenn der Flug annulliert wurde — kurz, in Ihrer Sprache und immer mit Quelle.',
    'Gdzie jest apteka, co można zabrać do bagażu podręcznego, kiedy boarding i co robić, gdy lot odwołano — krótko, w Twoim języku i zawsze ze źródłem.'],
  'search.airport': ['Аеропорт', 'Airport', 'Letisko', 'Flughafen', 'Lotnisko'],
  'search.airportPh': ['Місто або код, напр. KSC', 'City or code, e.g. KSC', 'Mesto alebo kód, napr. KSC', 'Stadt oder Code, z. B. KSC', 'Miasto lub kod, np. KSC'],
  'search.flight': ['Рейс', 'Flight', 'Let', 'Flug', 'Lot'],
  'search.optional': ['· необов’язково', '· optional', '· nepovinné', '· optional', '· opcjonalnie'],
  'popular': ['Популярні:', 'Popular:', 'Obľúbené:', 'Beliebt:', 'Popularne:'],
  'stats.247': ['відповіді без черги', 'answers without queues', 'odpovede bez čakania', 'Antworten ohne Warteschlange', 'odpowiedzi bez kolejki'],
  'stats.langs.b': ['5 мов', '5 languages', '5 jazykov', '5 Sprachen', '5 języków'],
  'stats.langs.s': ['УКР, EN + мова країни аеропорту', 'UK, EN + the airport country’s language', 'UK, EN + jazyk krajiny letiska', 'UK, EN + Sprache des Flughafenlandes', 'UK, EN + język kraju lotniska'],
  'stats.src': ['відповідей з джерелом', 'of answers with a source', 'odpovedí so zdrojom', 'der Antworten mit Quelle', 'odpowiedzi ze źródłem'],
  'preview.head.b': ['Аеропорт Košice', 'Košice Airport', 'Letisko Košice', 'Flughafen Košice', 'Lotnisko Koszyce'],
  'preview.head.s': ['FlyAsk · відповідає за кілька секунд', 'FlyAsk · answers in seconds', 'FlyAsk · odpovedá za pár sekúnd', 'FlyAsk · antwortet in Sekunden', 'FlyAsk · odpowiada w kilka sekund'],
  'preview.user': ['Чи є в аеропорту аптека і коли вона працює?', 'Is there a pharmacy at the airport and when is it open?', 'Je na letisku lekáreň a kedy je otvorená?', 'Gibt es am Flughafen eine Apotheke und wann hat sie geöffnet?', 'Czy na lotnisku jest apteka i kiedy jest otwarta?'],
  'preview.bot': [
    'Так. <b>Аптека Dr.Max</b> — зона вильоту, 1 поверх, біля гейту A2.',
    'Yes. <b>Dr.Max pharmacy</b> — departures area, 1st floor, next to gate A2.',
    'Áno. <b>Lekáreň Dr.Max</b> — odletová zóna, 1. poschodie, pri gate A2.',
    'Ja. <b>Apotheke Dr.Max</b> — Abflugbereich, 1. Stock, neben Gate A2.',
    'Tak. <b>Apteka Dr.Max</b> — strefa odlotów, 1. piętro, przy bramce A2.'],
  'preview.open': ['Відчинено · до 20:00', 'Open · until 20:00', 'Otvorené · do 20:00', 'Geöffnet · bis 20:00', 'Otwarte · do 20:00'],
  'preview.map': ['На карті', 'On the map', 'Na mape', 'Auf der Karte', 'Na mapie'],
  'preview.src': ['<b>Сайт аеропорту</b> · оновлено 12 хв тому', '<b>Airport website</b> · updated 12 min ago', '<b>Web letiska</b> · aktualizované pred 12 min', '<b>Flughafen-Website</b> · vor 12 Min. aktualisiert', '<b>Strona lotniska</b> · zaktualizowano 12 min temu'],
  'fc.flight.s': ['Затримка 25 хв · гейт B4', 'Delayed 25 min · gate B4', 'Meškanie 25 min · gate B4', '25 Min. Verspätung · Gate B4', 'Opóźnienie 25 min · bramka B4'],
  'fc.lang.b': ['Пишіть будь-якою мовою', 'Write in any language', 'Píšte v akomkoľvek jazyku', 'Schreiben Sie in jeder Sprache', 'Pisz w dowolnym języku'],
  'fc.lang.s': ['Відповімо так само', 'We answer the same way', 'Odpovieme rovnako', 'Wir antworten genauso', 'Odpowiemy tak samo'],
  'feat.eyebrow': ['З чим допомагаємо', 'What we help with', 'S čím pomáhame', 'Wobei wir helfen', 'W czym pomagamy'],
  'feat.h2': ['Усе, що зазвичай шукаєте на табло, сайті та в черзі до інфостійки', 'Everything you usually look for on the board, the website and in the queue at the info desk', 'Všetko, čo zvyčajne hľadáte na tabuli, webe a v rade pri informáciách', 'Alles, was Sie sonst auf der Anzeigetafel, der Website und in der Schlange am Infoschalter suchen', 'Wszystko, czego zwykle szukasz na tablicy, stronie i w kolejce do informacji'],
  'feat.p': ['Помічник поєднує сервіси аеропорту, дані про рейси та практичні поради — і пояснює їх простими словами.', 'The assistant combines airport services, flight data and practical tips — and explains them in plain words.', 'Asistent spája služby letiska, údaje o letoch a praktické rady — a vysvetľuje ich jednoducho.', 'Der Assistent verbindet Flughafendienste, Flugdaten und praktische Tipps — und erklärt sie in einfachen Worten.', 'Asystent łączy usługi lotniska, dane o lotach i praktyczne porady — i wyjaśnia je prostymi słowami.'],
  'feat.1.h': ['Послуги й години роботи', 'Services and opening hours', 'Služby a otváracie hodiny', 'Services und Öffnungszeiten', 'Usługi i godziny otwarcia'],
  'feat.1.p': ['Аптека, кафе, обмін валют, кімната матері й дитини — де знайти і чи відчинено зараз.', 'Pharmacy, cafés, currency exchange, baby room — where to find them and whether they are open now.', 'Lekáreň, kaviarne, zmenáreň, miestnosť pre matky s deťmi — kde ich nájsť a či je práve otvorené.', 'Apotheke, Cafés, Wechselstube, Babyraum — wo sie zu finden sind und ob gerade geöffnet ist.', 'Apteka, kawiarnie, kantor, pokój matki z dzieckiem — gdzie je znaleźć i czy są teraz otwarte.'],
  'feat.1.q': ['«Де можна поїсти до вильоту?»', '“Where can I eat before departure?”', '„Kde sa môžem najesť pred odletom?“', '„Wo kann ich vor dem Abflug essen?“', '„Gdzie mogę zjeść przed odlotem?”'],
  'feat.2.h': ['Правила без дрібного шрифту', 'Rules without the small print', 'Pravidlá bez drobného písma', 'Regeln ohne Kleingedrucktes', 'Zasady bez drobnego druku'],
  'feat.2.p': ['Безпека, рідини, павербанки, камера схову багажу — що можна, а що ні.', 'Security, liquids, power banks, luggage storage — what is allowed and what is not.', 'Bezpečnosť, tekutiny, powerbanky, úschovňa batožiny — čo sa smie a čo nie.', 'Sicherheit, Flüssigkeiten, Powerbanks, Gepäckaufbewahrung — was erlaubt ist und was nicht.', 'Bezpieczeństwo, płyny, powerbanki, przechowalnia bagażu — co wolno, a czego nie.'],
  'feat.2.q': ['«Чи можна взяти 200 мл крему?»', '“Can I take 200 ml of cream?”', '„Môžem si vziať 200 ml krému?“', '„Darf ich 200 ml Creme mitnehmen?“', '„Czy mogę zabrać 200 ml kremu?”'],
  'feat.3.h': ['Мій рейс', 'My flight', 'Môj let', 'Mein Flug', 'Mój lot'],
  'feat.3.p': ['Статус, гейт і час посадки — введіть номер рейсу, і ми стежитимемо за змінами.', 'Status, gate and boarding time — enter your flight number and we will keep track of changes.', 'Stav, gate a čas nástupu — zadajte číslo letu a budeme sledovať zmeny.', 'Status, Gate und Boardingzeit — geben Sie Ihre Flugnummer ein, wir verfolgen die Änderungen.', 'Status, bramka i godzina boardingu — wpisz numer lotu, a będziemy śledzić zmiany.'],
  'feat.3.q': ['«XY123 — коли посадка?»', '“XY123 — when is boarding?”', '„XY123 — kedy je nástup?“', '„XY123 — wann ist Boarding?“', '„XY123 — kiedy boarding?”'],
  'feat.4.h': ['Дорога до міста', 'Getting to the city', 'Cesta do mesta', 'Weg in die Stadt', 'Dojazd do miasta'],
  'feat.4.p': ['Автобус — розклад, ціна та де зупинка після виходу з терміналу.', 'Bus — timetable, fare and where the stop is after you leave the terminal.', 'Autobus — cestovný poriadok, cena a kde je zastávka po výstupe z terminálu.', 'Bus — Fahrplan, Preis und wo die Haltestelle nach dem Verlassen des Terminals ist.', 'Autobus — rozkład, cena i gdzie jest przystanek po wyjściu z terminalu.'],
  'feat.4.q': ['«Як дістатися до центру?»', '“How do I get to the centre?”', '„Ako sa dostanem do centra?“', '„Wie komme ich ins Zentrum?“', '„Jak dojechać do centrum?”'],
  'feat.5.h': ['Якщо щось пішло не так', 'If something goes wrong', 'Ak sa niečo pokazí', 'Wenn etwas schiefgeht', 'Jeśli coś poszło nie tak'],
  'feat.5.p': ['Затримка чи скасування: наступні кроки, ваші права й де отримати допомогу, зокрема PRM.', 'Delay or cancellation: next steps, your rights and where to get help, including PRM assistance.', 'Meškanie alebo zrušenie: ďalšie kroky, vaše práva a kde získať pomoc vrátane PRM.', 'Verspätung oder Annullierung: nächste Schritte, Ihre Rechte und wo Sie Hilfe bekommen, auch PRM.', 'Opóźnienie lub odwołanie: kolejne kroki, Twoje prawa i gdzie uzyskać pomoc, w tym PRM.'],
  'feat.5.q': ['«Рейс скасовано, я на візку — що робити?»', '“My flight is cancelled and I use a wheelchair — what now?”', '„Let je zrušený a som na vozíku — čo mám robiť?“', '„Mein Flug ist annulliert und ich sitze im Rollstuhl — was tun?“', '„Lot odwołany, poruszam się na wózku — co robić?”'],
  'feat.6.h': ['Без мовного бар’єру', 'No language barrier', 'Bez jazykovej bariéry', 'Keine Sprachbarriere', 'Bez bariery językowej'],
  'feat.6.p': ['Пишіть або говоріть своєю мовою — відповідь прийде нею ж, навіть якщо сайт аеропорту ні.', 'Write or speak in your language — the answer comes in it too, even if the airport website does not.', 'Píšte alebo hovorte svojím jazykom — odpoveď príde v ňom, aj keď web letiska nie.', 'Schreiben oder sprechen Sie in Ihrer Sprache — die Antwort kommt in derselben, auch wenn die Flughafen-Website es nicht tut.', 'Pisz lub mów w swoim języku — odpowiedź przyjdzie w nim, nawet jeśli strona lotniska nie.'],
  'how.h2': ['Три кроки від розгубленості до впевненості', 'Three steps from confusion to confidence', 'Tri kroky od zmätku k istote', 'Drei Schritte von Verwirrung zu Sicherheit', 'Trzy kroki od zagubienia do pewności'],
  'how.1.h': ['Оберіть аеропорт', 'Choose the airport', 'Vyberte letisko', 'Flughafen wählen', 'Wybierz lotnisko'],
  'how.1.p': ['Знайдіть його за містом чи кодом або оберіть зі списку популярних.', 'Find it by city or code, or pick one from the popular list.', 'Nájdite ho podľa mesta alebo kódu, prípadne vyberte zo zoznamu obľúbených.', 'Suchen Sie nach Stadt oder Code oder wählen Sie aus den beliebten.', 'Znajdź je po mieście lub kodzie albo wybierz z listy popularnych.'],
  'how.2.h': ['Запитайте своїми словами', 'Ask in your own words', 'Opýtajte sa vlastnými slovami', 'Fragen Sie mit eigenen Worten', 'Zapytaj własnymi słowami'],
  'how.2.p': ['Текстом чи голосом, будь-якою мовою. Або натисніть готову кнопку: «Послуги», «Мій рейс»…', 'By text or voice, in any language. Or tap a ready button: “Services”, “My flight”…', 'Textom alebo hlasom, v akomkoľvek jazyku. Alebo kliknite na hotové tlačidlo: „Služby“, „Môj let“…', 'Per Text oder Sprache, in jeder Sprache. Oder tippen Sie auf eine fertige Schaltfläche: „Services“, „Mein Flug“…', 'Tekstem lub głosem, w dowolnym języku. Albo kliknij gotowy przycisk: „Usługi”, „Mój lot”…'],
  'how.2.chip': ['«Де найближчий туалет?»', '“Where is the nearest toilet?”', '„Kde je najbližšie WC?“', '„Wo ist die nächste Toilette?“', '„Gdzie jest najbliższa toaleta?”'],
  'how.3.h': ['Отримайте відповідь із джерелом', 'Get an answer with a source', 'Získajte odpoveď so zdrojom', 'Antwort mit Quelle erhalten', 'Otrzymaj odpowiedź ze źródłem'],
  'how.3.p': ['Конкретно, з місцем на карті та посиланням, звідки ми це знаємо і наскільки дані свіжі.', 'Specific, with a place on the map and a link to where we know it from and how fresh the data is.', 'Konkrétne, s miestom na mape a odkazom, odkiaľ to vieme a aké čerstvé sú údaje.', 'Konkret, mit Ort auf der Karte und Link, woher wir es wissen und wie aktuell die Daten sind.', 'Konkretnie, z miejscem na mapie i linkiem, skąd to wiemy i jak świeże są dane.'],
  'how.3.chip': ['Джерело · оновлено 12 хв тому', 'Source · updated 12 min ago', 'Zdroj · aktualizované pred 12 min', 'Quelle · vor 12 Min. aktualisiert', 'Źródło · zaktualizowano 12 min temu'],
  'trust.h2': ['Чесно кажемо, коли не знаємо', 'We say so when we don’t know', 'Úprimne povieme, keď nevieme', 'Wir sagen ehrlich, wenn wir es nicht wissen', 'Uczciwie mówimy, gdy nie wiemy'],
  'trust.p': ['Помічник не вигадує. Кожна відповідь спирається на офіційні джерела, а якщо даних немає або вони застаріли — ви про це дізнаєтесь.', 'The assistant does not make things up. Every answer is based on official sources, and if there is no data or it is outdated, you will know.', 'Asistent si nič nevymýšľa. Každá odpoveď vychádza z oficiálnych zdrojov a ak údaje chýbajú alebo sú zastarané, dozviete sa to.', 'Der Assistent erfindet nichts. Jede Antwort stützt sich auf offizielle Quellen, und wenn Daten fehlen oder veraltet sind, erfahren Sie es.', 'Asystent niczego nie wymyśla. Każda odpowiedź opiera się na oficjalnych źródłach, a jeśli danych brak lub są nieaktualne — dowiesz się o tym.'],
  'trust.1.b': ['Джерело під кожною відповіддю', 'A source under every answer', 'Zdroj pod každou odpoveďou', 'Eine Quelle unter jeder Antwort', 'Źródło pod każdą odpowiedzią'],
  'trust.1.s': ['Сайт аеропорту, авіакомпанії, перевізника — з посиланням.', 'Airport, airline or carrier website — with a link.', 'Web letiska, leteckej spoločnosti, dopravcu — s odkazom.', 'Website des Flughafens, der Fluggesellschaft, des Verkehrsbetriebs — mit Link.', 'Strona lotniska, linii lotniczej, przewoźnika — z linkiem.'],
  'trust.2.b': ['Видно, наскільки свіжі дані', 'You can see how fresh the data is', 'Vidno, aké čerstvé sú údaje', 'Sie sehen, wie aktuell die Daten sind', 'Widać, jak świeże są dane'],
  'trust.2.s': ['«Оновлено 12 хв тому» замість здогадок.', '“Updated 12 min ago” instead of guesses.', '„Aktualizované pred 12 min“ namiesto dohadov.', '„Vor 12 Min. aktualisiert“ statt Vermutungen.', '„Zaktualizowano 12 min temu” zamiast domysłów.'],
  'trust.3.b': ['Нічого не обіцяємо від імені аеропорту', 'We promise nothing on behalf of the airport', 'Nič nesľubujeme v mene letiska', 'Wir versprechen nichts im Namen des Flughafens', 'Niczego nie obiecujemy w imieniu lotniska'],
  'trust.3.s': ['Компенсації й винятки — тільки з посиланням на правила.', 'Compensation and exceptions — only with a link to the rules.', 'Kompenzácie a výnimky — len s odkazom na pravidlá.', 'Entschädigungen und Ausnahmen — nur mit Link zu den Regeln.', 'Odszkodowania i wyjątki — tylko z linkiem do przepisów.'],
  'trust.user': ['З якого гейту мій рейс XY123?', 'Which gate is my flight XY123 at?', 'Z ktorého gate letí môj let XY123?', 'Von welchem Gate geht mein Flug XY123?', 'Z której bramki odlatuje mój lot XY123?'],
  'trust.bot': ['За останніми даними — <b>гейт B4</b>, посадка о 14:20.', 'According to the latest data — <b>gate B4</b>, boarding at 14:20.', 'Podľa posledných údajov — <b>gate B4</b>, nástup o 14:20.', 'Laut den neuesten Daten — <b>Gate B4</b>, Boarding um 14:20.', 'Według najnowszych danych — <b>bramka B4</b>, boarding o 14:20.'],
  'trust.unsure': ['Дані про гейт оновлено 40 хв тому. Гейт може змінитися — звіряйтеся з табло біля паспортного контролю.', 'Gate data was updated 40 min ago. The gate may change — check the board near passport control.', 'Údaje o gate boli aktualizované pred 40 min. Gate sa môže zmeniť — overte si to na tabuli pri pasovej kontrole.', 'Die Gate-Daten wurden vor 40 Min. aktualisiert. Das Gate kann sich ändern — prüfen Sie die Anzeige bei der Passkontrolle.', 'Dane o bramce zaktualizowano 40 min temu. Bramka może się zmienić — sprawdzaj tablicę przy kontroli paszportowej.'],
  'trust.src1': ['Табло вильотів KSC', 'KSC departures board', 'Tabuľa odletov KSC', 'Abflugtafel KSC', 'Tablica odlotów KSC'],
  'trust.src2': ['Авіакомпанія · статус рейсу', 'Airline · flight status', 'Letecká spoločnosť · stav letu', 'Fluggesellschaft · Flugstatus', 'Linia lotnicza · status lotu'],
  'ago.40m': ['40 хв тому', '40 min ago', 'pred 40 min', 'vor 40 Min.', '40 min temu'],
  'ago.1h': ['1 год тому', '1 h ago', 'pred 1 h', 'vor 1 Std.', '1 godz. temu'],
  'airports.h2': ['Оберіть, де ви зараз', 'Choose where you are now', 'Vyberte, kde práve ste', 'Wählen Sie, wo Sie gerade sind', 'Wybierz, gdzie teraz jesteś'],
  'cta.h2': ['Менше стресу в аеропорту. Більше певності в кожному кроці.', 'Less stress at the airport. More confidence at every step.', 'Menej stresu na letisku. Viac istoty pri každom kroku.', 'Weniger Stress am Flughafen. Mehr Sicherheit bei jedem Schritt.', 'Mniej stresu na lotnisku. Więcej pewności na każdym kroku.'],
  'cta.p': ['Відкрийте помічника свого аеропорту — реєстрація не потрібна.', 'Open your airport’s assistant — no sign-up needed.', 'Otvorte asistenta svojho letiska — registrácia nie je potrebná.', 'Öffnen Sie den Assistenten Ihres Flughafens — ohne Registrierung.', 'Otwórz asystenta swojego lotniska — bez rejestracji.'],
  'cta.start': ['Почати розмову', 'Start a conversation', 'Začať konverzáciu', 'Gespräch beginnen', 'Rozpocznij rozmowę'],
  'home.pick': ['Обрати {city}', 'Choose {city}', 'Vybrať {city}', '{city} wählen', 'Wybierz {city}'],
  'home.boardOnline': ['Табло онлайн', 'Live board', 'Tabuľa online', 'Live-Anzeige', 'Tablica online'],
  'home.soon.h': ['Ваш аеропорт', 'Your airport', 'Vaše letisko', 'Ihr Flughafen', 'Twoje lotnisko'],
  'home.soon.p': ['Підключимо дані за кілька днів', 'We can connect the data in a few days', 'Údaje pripojíme za pár dní', 'Wir binden die Daten in wenigen Tagen an', 'Podłączymy dane w kilka dni'],
  'home.soon.badge': ['Скоро', 'Soon', 'Čoskoro', 'Bald', 'Wkrótce'],
  'home.err.server': ['Сервер недоступний. Запустіть бекенд: uvicorn app.main:app --reload', 'The server is unavailable. Start the backend: uvicorn app.main:app --reload', 'Server je nedostupný. Spustite backend: uvicorn app.main:app --reload', 'Der Server ist nicht erreichbar. Backend starten: uvicorn app.main:app --reload', 'Serwer jest niedostępny. Uruchom backend: uvicorn app.main:app --reload'],
  'home.err.airport': ['Вкажіть аеропорт: місто або 3-літерний код (KSC, VIE…)', 'Enter an airport: a city or a 3-letter code (KSC, VIE…)', 'Zadajte letisko: mesto alebo 3-písmenový kód (KSC, VIE…)', 'Geben Sie einen Flughafen an: Stadt oder 3-stelliger Code (KSC, VIE…)', 'Podaj lotnisko: miasto lub 3-literowy kod (KSC, VIE…)'],

  // ---- airport page (airport.html, airport.js)
  'ap.title': ['FlyAsk — аеропорт', 'FlyAsk — airport', 'FlyAsk — letisko', 'FlyAsk — Flughafen', 'FlyAsk — lotnisko'],
  'ap.default': ['Аеропорт {iata}', 'Airport {iata}', 'Letisko {iata}', 'Flughafen {iata}', 'Lotnisko {iata}'],
  'ap.back': ['На головну', 'Home', 'Na úvod', 'Zur Startseite', 'Strona główna'],
  'ap.crumb': ['Аеропорти › {city}', 'Airports › {city}', 'Letiská › {city}', 'Flughäfen › {city}', 'Lotniska › {city}'],
  'ap.live': ['Працює у звичайному режимі', 'Operating normally', 'Prevádzka bez obmedzení', 'Normaler Betrieb', 'Działa normalnie'],
  'ap.localTime': ['місцевого часу', 'local time', 'miestneho času', 'Ortszeit', 'czasu lokalnego'],
  'ap.yourFlight': ['Ваш рейс', 'Your flight', 'Váš let', 'Ihr Flug', 'Twój lot'],
  'ap.howToGo': ['Як дійти', 'Directions', 'Ako sa dostať', 'Wegbeschreibung', 'Jak dojść'],
  'ask.gate': ['Як дійти до мого гейту?', 'How do I get to my gate?', 'Ako sa dostanem k môjmu gate?', 'Wie komme ich zu meinem Gate?', 'Jak dojść do mojej bramki?'],
  'loading': ['Завантажуємо…', 'Loading…', 'Načítavame…', 'Wird geladen…', 'Ładowanie…'],
  'loading.data': ['Завантажуємо дані…', 'Loading data…', 'Načítavame údaje…', 'Daten werden geladen…', 'Ładowanie danych…'],
  'tab.home': ['Головна', 'Home', 'Úvod', 'Start', 'Start'],
  'tab.services': ['Послуги', 'Services', 'Služby', 'Services', 'Usługi'],
  'tab.rules': ['Правила', 'Rules', 'Pravidlá', 'Regeln', 'Zasady'],
  'tab.city': ['До міста', 'To the city', 'Do mesta', 'In die Stadt', 'Do miasta'],
  'tab.help': ['Допомога', 'Help', 'Pomoc', 'Hilfe', 'Pomoc'],
  'board.h': ['Табло', 'Flight board', 'Tabuľa letov', 'Fluganzeige', 'Tablica lotów'],
  'board.sub': ['Натисніть на рейс, щоб побачити деталі.', 'Tap a flight to see the details.', 'Kliknite na let a uvidíte podrobnosti.', 'Tippen Sie auf einen Flug, um Details zu sehen.', 'Kliknij lot, aby zobaczyć szczegóły.'],
  'board.type': ['Тип табло', 'Board type', 'Typ tabule', 'Art der Anzeige', 'Rodzaj tablicy'],
  'board.dep': ['Виліт', 'Departures', 'Odlety', 'Abflüge', 'Odloty'],
  'board.arr': ['Приліт', 'Arrivals', 'Prílety', 'Ankünfte', 'Przyloty'],
  'board.loading': ['Завантажуємо табло…', 'Loading the board…', 'Načítavame tabuľu…', 'Anzeige wird geladen…', 'Ładowanie tablicy…'],
  'board.unavailable': ['Табло зараз недоступне.', 'The board is unavailable right now.', 'Tabuľa je momentálne nedostupná.', 'Die Anzeige ist gerade nicht verfügbar.', 'Tablica jest teraz niedostępna.'],
  'board.none': ['Рейсів зараз немає.', 'No flights right now.', 'Momentálne žiadne lety.', 'Derzeit keine Flüge.', 'Brak lotów w tej chwili.'],
  'th.time': ['Час', 'Time', 'Čas', 'Zeit', 'Godz.'],
  'th.to': ['Куди', 'To', 'Kam', 'Nach', 'Dokąd'],
  'th.from': ['Звідки', 'From', 'Odkiaľ', 'Von', 'Skąd'],
  'th.flight': ['Рейс', 'Flight', 'Let', 'Flug', 'Lot'],
  'th.status': ['Статус', 'Status', 'Stav', 'Status', 'Status'],
  'more.collapse': ['Згорнути', 'Show less', 'Zbaliť', 'Weniger anzeigen', 'Zwiń'],
  'more.flights': ['Показати всі рейси ({n})', 'Show all flights ({n})', 'Zobraziť všetky lety ({n})', 'Alle Flüge anzeigen ({n})', 'Pokaż wszystkie loty ({n})'],
  'more.all': ['Показати всі ({n})', 'Show all ({n})', 'Zobraziť všetky ({n})', 'Alle anzeigen ({n})', 'Pokaż wszystkie ({n})'],
  'fl.flight': ['Рейс', 'Flight', 'Let', 'Flug', 'Lot'],
  'fl.dep': ['Виліт', 'Departure', 'Odlet', 'Abflug', 'Odlot'],
  'fl.arr': ['Приліт', 'Arrival', 'Prílet', 'Ankunft', 'Przylot'],
  'fl.checkin': ['Реєстрація', 'Check-in', 'Check-in', 'Check-in', 'Odprawa'],
  'fl.baggage': ['Багаж', 'Baggage', 'Batožina', 'Gepäck', 'Bagaż'],
  'fl.terminal': ['Термінал', 'Terminal', 'Terminál', 'Terminal', 'Terminal'],
  'fl.gate': ['Гейт', 'Gate', 'Gate', 'Gate', 'Bramka'],
  'fl.updated': ['оновлено {ago}', 'updated {ago}', 'aktualizované {ago}', 'aktualisiert {ago}', 'zaktualizowano {ago}'],
  'fl.enter': ['Введіть номер рейсу вгорі або оберіть рейс у табло.', 'Enter a flight number above or pick a flight on the board.', 'Zadajte číslo letu hore alebo vyberte let na tabuli.', 'Geben Sie oben eine Flugnummer ein oder wählen Sie einen Flug auf der Anzeige.', 'Wpisz numer lotu powyżej lub wybierz lot z tablicy.'],
  'fl.searching': ['Шукаємо рейс {n}…', 'Looking for flight {n}…', 'Hľadáme let {n}…', 'Flug {n} wird gesucht…', 'Szukamy lotu {n}…'],
  'fl.notFound': ['Рейс {n} не знайдено в аеропорту {iata}.', 'Flight {n} was not found at {iata}.', 'Let {n} sa na letisku {iata} nenašiel.', 'Flug {n} wurde am Flughafen {iata} nicht gefunden.', 'Nie znaleziono lotu {n} na lotnisku {iata}.'],
  'fl.error': ['Не вдалося отримати дані рейсу. Спробуйте ще раз.', 'Could not get the flight data. Please try again.', 'Údaje o lete sa nepodarilo získať. Skúste to znova.', 'Flugdaten konnten nicht abgerufen werden. Bitte erneut versuchen.', 'Nie udało się pobrać danych lotu. Spróbuj ponownie.'],
  'fl.delay': ['Затримка {n} хв', 'Delayed {n} min', 'Meškanie {n} min', '{n} Min. Verspätung', 'Opóźnienie {n} min'],
  'src.flight': ['Рейс {n}', 'Flight {n}', 'Let {n}', 'Flug {n}', 'Lot {n}'],
  'src.dep': ['Табло вильотів', 'Departures board', 'Tabuľa odletov', 'Abflugtafel', 'Tablica odlotów'],
  'src.arr': ['Табло прильотів', 'Arrivals board', 'Tabuľa príletov', 'Ankunftstafel', 'Tablica przylotów'],
  'strip.deps': ['Відправлення:', 'Departures:', 'Odchody:', 'Abfahrten:', 'Odjazdy:'],
  'strip.onward': ['Далі з вокзалу:', 'Onward from the station:', 'Ďalej zo stanice:', 'Weiter vom Bahnhof:', 'Dalej z dworca:'],
  'strip.howTo': ['Як доїхати до {x}?', 'How do I get to {x}?', 'Ako sa dostanem do {x}?', 'Wie komme ich nach {x}?', 'Jak dojechać do {x}?'],
  'grp.food_and_drinks': ['Їжа та кава', 'Food and coffee', 'Jedlo a káva', 'Essen und Kaffee', 'Jedzenie i kawa'],
  'grp.shops': ['Магазини', 'Shops', 'Obchody', 'Geschäfte', 'Sklepy'],
  'grp.cash': ['Гроші', 'Money', 'Peniaze', 'Geld', 'Pieniądze'],
  'grp.parking_and_cars': ['Авто й паркування', 'Cars and parking', 'Autá a parkovanie', 'Auto und Parken', 'Auta i parkingi'],
  'grp.pharmacy': ['Аптека', 'Pharmacy', 'Lekáreň', 'Apotheke', 'Apteka'],
  'grp.wifi': ['Wi-Fi', 'Wi-Fi', 'Wi-Fi', 'WLAN', 'Wi-Fi'],
  'grp.lounge': ['Бізнес-зали', 'Lounges', 'Salóniky', 'Lounges', 'Saloniki'],
  'grp.family': ['Для дітей', 'For children', 'Pre deti', 'Für Kinder', 'Dla dzieci'],
  'grp.luggage_storage': ['Камера схову', 'Luggage storage', 'Úschovňa batožiny', 'Gepäckaufbewahrung', 'Przechowalnia bagażu'],
  'grp.info': ['Інформація', 'Information', 'Informácie', 'Information', 'Informacja'],
  'sub.cafe': ['Кафе', 'Café', 'Kaviareň', 'Café', 'Kawiarnia'],
  'sub.restaurant': ['Ресторан', 'Restaurant', 'Reštaurácia', 'Restaurant', 'Restauracja'],
  'sub.fast_food': ['Фастфуд', 'Fast food', 'Rýchle občerstvenie', 'Schnellimbiss', 'Fast food'],
  'sub.bar': ['Бар', 'Bar', 'Bar', 'Bar', 'Bar'],
  'sub.pub': ['Паб', 'Pub', 'Pub', 'Pub', 'Pub'],
  'sub.atm': ['Банкомат', 'ATM', 'Bankomat', 'Geldautomat', 'Bankomat'],
  'sub.bank': ['Банк', 'Bank', 'Banka', 'Bank', 'Bank'],
  'sub.bureau_de_change': ['Обмін валют', 'Currency exchange', 'Zmenáreň', 'Wechselstube', 'Kantor'],
  'sub.parking': ['Паркування', 'Parking', 'Parkovanie', 'Parkplatz', 'Parking'],
  'sub.car_rental': ['Оренда авто', 'Car rental', 'Požičovňa áut', 'Autovermietung', 'Wypożyczalnia aut'],
  'sub.pharmacy': ['Аптека', 'Pharmacy', 'Lekáreň', 'Apotheke', 'Apteka'],
  'sub.shop': ['Магазин', 'Shop', 'Obchod', 'Geschäft', 'Sklep'],
  'hours.none': ['години не вказані', 'hours not given', 'otváracie hodiny neuvedené', 'keine Öffnungszeiten', 'brak godzin otwarcia'],
  'verdict.allowed': ['можна', 'allowed', 'povolené', 'erlaubt', 'można'],
  'verdict.forbidden': ['не можна', 'not allowed', 'zakázané', 'verboten', 'nie można'],
  'verdict.declare': ['задекларувати', 'declare', 'treba deklarovať', 'anmelden', 'zadeklarować'],
  'verdict.limited': ['з обмеженнями', 'with limits', 's obmedzeniami', 'mit Einschränkungen', 'z ograniczeniami'],
  'verdict.more': ['докладніше →', 'more →', 'viac →', 'mehr →', 'więcej →'],
  'mode.bus': ['Автобус', 'Bus', 'Autobus', 'Bus', 'Autobus'],
  'mode.trolleybus': ['Тролейбус', 'Trolleybus', 'Trolejbus', 'Oberleitungsbus', 'Trolejbus'],
  'mode.tram': ['Трамвай', 'Tram', 'Električka', 'Straßenbahn', 'Tramwaj'],
  'mode.light_rail': ['Швидкісний трамвай', 'Light rail', 'Rýchlodráha', 'Stadtbahn', 'Szybki tramwaj'],
  'mode.subway': ['Метро', 'Metro', 'Metro', 'U-Bahn', 'Metro'],
  'mode.route': ['Маршрут', 'Route', 'Linka', 'Linie', 'Linia'],
  'city.centre': ['центр', 'centre', 'centrum', 'Zentrum', 'centrum'],
  'city.exit': ['Виходьте: {s}', 'Get off at: {s}', 'Vystúpte: {s}', 'Aussteigen: {s}', 'Wysiądź: {s}'],
  'city.stops': ['{n} зуп.', '{n} stops', '{n} zast.', '{n} Halt.', '{n} przyst.'],
  'city.toCentre': ['● до центру', '● to the centre', '● do centra', '● ins Zentrum', '● do centrum'],
  'city.km': ['● {km} км від центру', '● {km} km from the centre', '● {km} km od centra', '● {km} km vom Zentrum', '● {km} km od centrum'],
  'live.services': ['Що є в аеропорту', 'What the airport has', 'Čo je na letisku', 'Was es am Flughafen gibt', 'Co jest na lotnisku'],
  'live.city': ['Як доїхати до центру {city}', 'How to get to the centre of {city}', 'Ako sa dostať do centra: {city}', 'So kommen Sie ins Zentrum von {city}', 'Jak dojechać do centrum: {city}'],
  'live.rules': ['Правила, що діють у цьому аеропорту', 'Rules that apply at this airport', 'Pravidlá platné na tomto letisku', 'Regeln an diesem Flughafen', 'Zasady obowiązujące na tym lotnisku'],
  'live.help': ['Ваші права пасажира в ЄС', 'Your EU passenger rights', 'Vaše práva cestujúceho v EÚ', 'Ihre Fluggastrechte in der EU', 'Twoje prawa pasażera w UE'],
  'tabs.error': ['Не вдалося завантажити розділи.', 'Could not load the sections.', 'Sekcie sa nepodarilo načítať.', 'Bereiche konnten nicht geladen werden.', 'Nie udało się wczytać sekcji.'],
  'chat.aria': ['Чат з помічником', 'Chat with the assistant', 'Chat s asistentom', 'Chat mit dem Assistenten', 'Czat z asystentem'],
  'chat.title': ['Помічник аеропорту', 'Airport assistant', 'Asistent letiska', 'Flughafen-Assistent', 'Asystent lotniska'],
  'chat.sub': ['Відповідає з офіційних джерел', 'Answers from official sources', 'Odpovedá z oficiálnych zdrojov', 'Antwortet aus offiziellen Quellen', 'Odpowiada na podstawie oficjalnych źródeł'],
  'chat.subIata': ['Відповідає з офіційних джерел {iata}', 'Answers from official sources · {iata}', 'Odpovedá z oficiálnych zdrojov · {iata}', 'Antwortet aus offiziellen Quellen · {iata}', 'Odpowiada na podstawie oficjalnych źródeł · {iata}'],
  'chat.reset': ['Почати заново', 'Start over', 'Začať odznova', 'Neu beginnen', 'Zacznij od nowa'],
  'chat.how': ['Як ми це дізналися', 'How we know this', 'Ako to vieme', 'Woher wir das wissen', 'Skąd to wiemy'],
  'chat.howP': ['Відповіді спираються лише на офіційні джерела. Якщо даних немає або вони застаріли — ми так і скажемо.', 'Answers rely only on official sources. If there is no data or it is outdated, we will say so.', 'Odpovede vychádzajú len z oficiálnych zdrojov. Ak údaje chýbajú alebo sú zastarané, povieme to.', 'Die Antworten stützen sich nur auf offizielle Quellen. Fehlen Daten oder sind sie veraltet, sagen wir es.', 'Odpowiedzi opierają się wyłącznie na oficjalnych źródłach. Jeśli danych brak lub są nieaktualne — powiemy o tym.'],
  'chat.question': ['Ваше питання', 'Your question', 'Vaša otázka', 'Ihre Frage', 'Twoje pytanie'],
  'chat.send': ['Надіслати', 'Send', 'Odoslať', 'Senden', 'Wyślij'],
  'chat.today': ['Сьогодні, {time}', 'Today, {time}', 'Dnes, {time}', 'Heute, {time}', 'Dziś, {time}'],
  'chat.hello': [
    'Вітаю! Я помічник аеропорту {city}. Запитайте про рейс, послуги, правила чи дорогу до міста — відповім із джерелом.',
    'Hello! I am the {city} airport assistant. Ask about your flight, services, rules or getting to the city — I will answer with a source.',
    'Dobrý deň! Som asistent letiska {city}. Pýtajte sa na let, služby, pravidlá alebo cestu do mesta — odpoviem so zdrojom.',
    'Hallo! Ich bin der Assistent des Flughafens {city}. Fragen Sie nach Ihrem Flug, Services, Regeln oder dem Weg in die Stadt — ich antworte mit Quelle.',
    'Dzień dobry! Jestem asystentem lotniska {city}. Zapytaj o lot, usługi, zasady lub dojazd do miasta — odpowiem ze źródłem.'],
  'chat.updated': ['оновлено {d}', 'updated {d}', 'aktualizované {d}', 'aktualisiert {d}', 'zaktualizowano {d}'],
  'chat.error': ['Не вдалося з’єднатися з помічником. Спробуйте ще раз або зверніться до інфостійки.', 'Could not reach the assistant. Please try again or ask the information desk.', 'Nepodarilo sa spojiť s asistentom. Skúste to znova alebo sa obráťte na informácie.', 'Der Assistent ist nicht erreichbar. Bitte erneut versuchen oder an den Infoschalter wenden.', 'Nie udało się połączyć z asystentem. Spróbuj ponownie lub zwróć się do punktu informacyjnego.'],
  'sug.boarding': ['Коли посадка на {f}?', 'When is boarding for {f}?', 'Kedy je nástup na {f}?', 'Wann ist Boarding für {f}?', 'Kiedy boarding na {f}?'],
  'sug.boardingMine': ['Коли посадка на мій рейс?', 'When is boarding for my flight?', 'Kedy je nástup na môj let?', 'Wann ist Boarding für meinen Flug?', 'Kiedy boarding na mój lot?'],
  'sug.wheelchair': ['Рейс скасовано, я на візку', 'My flight is cancelled, I use a wheelchair', 'Let je zrušený, som na vozíku', 'Flug annulliert, ich sitze im Rollstuhl', 'Lot odwołany, poruszam się na wózku'],
  'sug.powerbank': ['Чи можна павербанк?', 'Can I take a power bank?', 'Môžem si vziať powerbanku?', 'Darf ich eine Powerbank mitnehmen?', 'Czy mogę zabrać powerbank?'],

  // ---- voice input (Web Speech API; the browser's speech service recognises the audio)
  'mic.start': ['Голосовий ввід — скажіть питання (розпізнає мовний сервіс браузера)', 'Voice input — speak your question (recognised by your browser’s speech service)', 'Hlasový vstup — povedzte otázku (rozpoznáva rečová služba prehliadača)', 'Spracheingabe — Frage sprechen (erkannt vom Sprachdienst Ihres Browsers)', 'Wprowadzanie głosowe — powiedz pytanie (rozpoznaje usługa mowy przeglądarki)'],
  'mic.stop': ['Зупинити запис', 'Stop listening', 'Zastaviť nahrávanie', 'Zuhören beenden', 'Zatrzymaj nagrywanie'],
  'mic.listening': ['Слухаю… говоріть', 'Listening… speak now', 'Počúvam… hovorte', 'Ich höre zu… sprechen Sie', 'Słucham… mów'],
  'mic.denied': ['Доступ до мікрофона заблоковано — дозвольте його в браузері', 'Microphone access is blocked — allow it in the browser', 'Prístup k mikrofónu je zablokovaný — povoľte ho v prehliadači', 'Mikrofonzugriff blockiert — im Browser erlauben', 'Dostęp do mikrofonu zablokowany — zezwól w przeglądarce'],
  'mic.noSpeech': ['Нічого не почув — спробуйте ще раз', 'Didn’t hear anything — try again', 'Nič som nepočul — skúste to znova', 'Nichts gehört — bitte erneut versuchen', 'Nic nie usłyszałem — spróbuj ponownie'],
  'mic.noDevice': ['Мікрофон не знайдено', 'No microphone found', 'Mikrofón sa nenašiel', 'Kein Mikrofon gefunden', 'Nie znaleziono mikrofonu'],
  'mic.error': ['Голосовий ввід зараз недоступний — напишіть, будь ласка', 'Voice input is not available right now — please type', 'Hlasový vstup teraz nie je dostupný — napíšte, prosím', 'Spracheingabe gerade nicht verfügbar — bitte tippen', 'Wprowadzanie głosowe jest teraz niedostępne — napisz'],

  // ---- connecting a new airport (js/onboarding.js)
  'onb.loadingData': ['Завантажуємо дані аеропорту', 'Loading airport data', 'Načítavame údaje letiska', 'Flughafendaten werden geladen', 'Ładujemy dane lotniska'],

  // ---- weather widget on Головна (Open-Meteo numbers; words and tips are made on the page)
  'wx.h': ['Погода', 'Weather', 'Počasie', 'Wetter', 'Pogoda'],
  'wx.now': ['Зараз · {city}', 'Now · {city}', 'Teraz · {city}', 'Jetzt · {city}', 'Teraz · {city}'],
  'wx.nowShort': ['Зараз', 'Now', 'Teraz', 'Jetzt', 'Teraz'],
  'wx.current': ['Поточна погода в аеропорту', 'Current weather at the airport', 'Aktuálne počasie na letisku', 'Aktuelles Wetter am Flughafen', 'Aktualna pogoda na lotnisku'],
  'wx.at': ['Прогноз на {time}', 'Forecast for {time}', 'Predpoveď na {time}', 'Vorhersage für {time}', 'Prognoza na {time}'],
  'wx.hours': ['Погода по годинах', 'Weather by the hour', 'Počasie po hodinách', 'Wetter pro Stunde', 'Pogoda godzina po godzinie'],
  'wx.arrival': ['Під час прильоту · {city}', 'When you land · {city}', 'Pri prílete · {city}', 'Bei der Landung · {city}', 'Po przylocie · {city}'],
  'wx.arrAt': ['{flight} · приліт {time}', '{flight} · lands {time}', '{flight} · prílet {time}', '{flight} · Landung {time}', '{flight} · przylot {time}'],
  'wx.arrivalQ': ['Яка погода, коли ви прилетите?', 'What will the weather be when you land?', 'Aké bude počasie, keď priletíte?', 'Wie ist das Wetter bei Ihrer Landung?', 'Jaka będzie pogoda, gdy wylądujesz?'],
  'wx.noFlight': ['Введіть свій рейс — покажемо погоду на місці в годину прильоту.', 'Enter your flight and we’ll show the weather there at landing time.', 'Zadajte svoj let — ukážeme počasie na mieste v čase príletu.', 'Geben Sie Ihren Flug ein — wir zeigen das Wetter dort zur Landezeit.', 'Wpisz swój lot — pokażemy pogodę na miejscu w godzinie przylotu.'],
  'wx.arrNone': ['Для цього рейсу прогноз на приліт зараз недоступний.', 'No landing forecast for this flight right now.', 'Pre tento let teraz nie je predpoveď na prílet.', 'Für diesen Flug gibt es gerade keine Landevorhersage.', 'Dla tego lotu prognoza na przylot jest teraz niedostępna.'],
  'wx.tooFar': ['Прогноз на цей день ще недоступний.', 'There is no forecast for that day yet.', 'Predpoveď na tento deň ešte nie je.', 'Für diesen Tag gibt es noch keine Vorhersage.', 'Prognoza na ten dzień nie jest jeszcze dostępna.'],
  'wx.error': ['Погода зараз недоступна.', 'Weather is unavailable right now.', 'Počasie je teraz nedostupné.', 'Wetter ist gerade nicht verfügbar.', 'Pogoda jest teraz niedostępna.'],
  'wx.wind': ['вітер {n} км/год', 'wind {n} km/h', 'vietor {n} km/h', 'Wind {n} km/h', 'wiatr {n} km/h'],
  'wx.mm': ['опади {n} мм', 'precipitation {n} mm', 'zrážky {n} mm', 'Niederschlag {n} mm', 'opady {n} mm'],
  'wx.prob': ['ймовірність опадів {n}%', 'chance of rain {n}%', 'šanca zrážok {n} %', 'Regenwahrscheinlichkeit {n} %', 'szansa opadów {n}%'],
  'wx.warmer': ['на {n}° тепліше, ніж зараз · {city}', '{n}° warmer than now in {city}', 'o {n}° teplejšie ako teraz · {city}', '{n}° wärmer als jetzt in {city}', 'o {n}° cieplej niż teraz · {city}'],
  'wx.colder': ['на {n}° холодніше, ніж зараз · {city}', '{n}° colder than now in {city}', 'o {n}° chladnejšie ako teraz · {city}', '{n}° kälter als jetzt in {city}', 'o {n}° zimniej niż teraz · {city}'],
  'wx.same': ['так само, як зараз · {city}', 'same as now in {city}', 'rovnako ako teraz · {city}', 'wie jetzt in {city}', 'tak samo jak teraz · {city}'],
  'wx.tip.umbrella': ['Візьміть парасольку', 'Take an umbrella', 'Vezmite si dáždnik', 'Regenschirm mitnehmen', 'Weź parasol'],
  'wx.tip.cold': ['Холодно — тепла куртка', 'Cold — bring a warm jacket', 'Zima — teplá bunda', 'Kalt — warme Jacke', 'Zimno — ciepła kurtka'],
  'wx.tip.ice': ['Можлива ожеледиця', 'Icy roads possible', 'Možná poľadovica', 'Glätte möglich', 'Możliwa gołoledź'],
  'wx.tip.heat': ['Спека — візьміть воду', 'Hot — take water', 'Horúco — vezmite si vodu', 'Heiß — Wasser mitnehmen', 'Upał — weź wodę'],
  'wx.tip.fog': ['Туман — погана видимість', 'Fog — low visibility', 'Hmla — zlá viditeľnosť', 'Nebel — schlechte Sicht', 'Mgła — słaba widoczność'],
  'wx.tip.wind': ['Сильний вітер', 'Strong wind', 'Silný vietor', 'Starker Wind', 'Silny wiatr'],
  'wx.tip.storm': ['Гроза', 'Thunderstorm', 'Búrka', 'Gewitter', 'Burza'],
  'wx.tip.ok': ['Без сюрпризів', 'No surprises', 'Bez prekvapení', 'Keine Überraschungen', 'Bez niespodzianek'],
  'wx.k.clear': ['ясно', 'clear', 'jasno', 'klar', 'bezchmurnie'],
  'wx.k.partly': ['мінлива хмарність', 'partly cloudy', 'polojasno', 'teilweise bewölkt', 'częściowe zachmurzenie'],
  'wx.k.cloudy': ['хмарно', 'overcast', 'zamračené', 'bedeckt', 'pochmurno'],
  'wx.k.fog': ['туман', 'fog', 'hmla', 'Nebel', 'mgła'],
  'wx.k.drizzle': ['мряка', 'drizzle', 'mrholenie', 'Nieselregen', 'mżawka'],
  'wx.k.rain': ['дощ', 'rain', 'dážď', 'Regen', 'deszcz'],
  'wx.k.showers': ['злива', 'showers', 'prehánky', 'Schauer', 'przelotne opady'],
  'wx.k.snow': ['сніг', 'snow', 'sneh', 'Schnee', 'śnieg'],
  'wx.k.thunder': ['гроза', 'thunderstorm', 'búrka', 'Gewitter', 'burza'],
  'wx.k.unknown': ['—', '—', '—', '—', '—'],
  'src.weather': ['Прогноз погоди', 'Weather forecast', 'Predpoveď počasia', 'Wettervorhersage', 'Prognoza pogody'],

  // ---- api.js: time ago and flight statuses
  'ago.now': ['щойно', 'just now', 'práve teraz', 'gerade eben', 'przed chwilą'],
  'ago.min': ['{n} хв тому', '{n} min ago', 'pred {n} min', 'vor {n} Min.', '{n} min temu'],
  'ago.h': ['{n} год тому', '{n} h ago', 'pred {n} h', 'vor {n} Std.', '{n} godz. temu'],
  'ago.d': ['{n} дн тому', '{n} d ago', 'pred {n} d', 'vor {n} T.', '{n} dni temu'],
  'st.cancelled': ['Скасовано', 'Cancelled', 'Zrušený', 'Annulliert', 'Odwołany'],
  'st.diverted': ['Змінено маршрут', 'Diverted', 'Presmerovaný', 'Umgeleitet', 'Przekierowany'],
  'st.delayed': ['Затримка', 'Delayed', 'Meškanie', 'Verspätet', 'Opóźniony'],
  'st.boarding': ['Посадка', 'Boarding', 'Nástup', 'Boarding', 'Boarding'],
  'st.gateClosed': ['Гейт закрито', 'Gate closed', 'Gate zatvorený', 'Gate geschlossen', 'Bramka zamknięta'],
  'st.checkin': ['Реєстрація', 'Check-in', 'Check-in', 'Check-in', 'Odprawa'],
  'st.departed': ['Вилетів', 'Departed', 'Odletel', 'Abgeflogen', 'Odleciał'],
  'st.landed': ['Приземлився', 'Landed', 'Pristál', 'Gelandet', 'Wylądował'],
  'st.arrived': ['Прибув', 'Arrived', 'Prileteli', 'Angekommen', 'Przyleciał'],
  'st.expected': ['Очікується', 'Expected', 'Očakávaný', 'Erwartet', 'Oczekiwany'],
  'st.onTime': ['Вчасно', 'On time', 'Načas', 'Pünktlich', 'Na czas'],
  'st.scheduled': ['За розкладом', 'Scheduled', 'Podľa plánu', 'Planmäßig', 'Planowo'],
};

let local = null;        // third language of the open airport (sk/de/pl) or null
const DEFAULT = 'en';
let current = DEFAULT;
let onChange = null;

const stored = () => localStorage.getItem('lang') || DEFAULT;
const available = (l) => BASE.includes(l) || (l && l === local);
/** Stored choice if this page offers it, otherwise English (the stored choice is kept). */
const pick = () => (available(stored()) ? stored() : DEFAULT);

export const getLang = () => current;
export const locale = () => LOCALE[current];
export const isLocal = (l) => LANGS.includes(l) && !BASE.includes(l);
/** Third language saved by the passenger earlier (sk/de/pl) or null. */
export const storedLocal = () => (isLocal(stored()) ? stored() : null);

/** t('fl.searching', {n: 'W46158'}): text in the current language; Ukrainian if a key misses. */
export function t(key, vars = {}) {
  const row = DICT[key];
  if (!row) return key;
  const s = row[LANGS.indexOf(current)] || row[0];
  return s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
}

/** t(key) if the dictionary has it, otherwise the fallback (e.g. a name from the API). */
export const tOr = (key, fallback) => (DICT[key] ? t(key) : fallback);

/** Static tab content from data/airport-*.json: same structure, texts in the current language. */
const TEXT_FIELDS = new Set(['h', 'p', 'ask', 'b', 's', 'em', 'title', 'link', 'link_ask', 'name', 'meta', 'soon', 'line']);
export function translateTabs(node, field = null) {
  if (typeof node === 'string') {
    if (!field || current === 'uk') return node;
    return TABS[node]?.[LANGS.indexOf(current) - 1] || node;
  }
  if (Array.isArray(node)) {
    // badge: [icon, text]
    if (field === 'badge') return [node[0], translateTabs(node[1], 'badge')];
    if (field === 'needs') return node;
    return node.map((x) => translateTabs(x, field && TEXT_FIELDS.has(field) ? field : null));
  }
  if (node && typeof node === 'object') {
    return Object.fromEntries(Object.entries(node).map(([k, v]) => [k, translateTabs(v, TEXT_FIELDS.has(k) || k === 'badge' ? k : null)]));
  }
  return node;
}

/** Fill static HTML: data-t (text), data-t-html (our markup), data-t-ph/-title/-aria/-ask (attributes). */
export function applyI18n(root = document) {
  document.documentElement.lang = current;
  root.querySelectorAll('[data-t]').forEach((n) => { n.textContent = t(n.dataset.t); });
  root.querySelectorAll('[data-t-html]').forEach((n) => { n.innerHTML = t(n.dataset.tHtml); });
  for (const [data, attr] of [['tPh', 'placeholder'], ['tTitle', 'title'], ['tAria', 'aria-label'], ['tAsk', 'data-ask']]) {
    const sel = `[data-${data.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}]`;
    root.querySelectorAll(sel).forEach((n) => n.setAttribute(attr, t(n.dataset[data])));
  }
}

function render() {
  const prev = current;
  current = pick();
  document.querySelectorAll('[data-lang-seg]').forEach((seg) => {
    let third = seg.querySelector('[data-lang-local]');
    if (!third) {
      third = Object.assign(document.createElement('button'), { type: 'button' });
      third.dataset.langLocal = '';
      seg.append(third);
    }
    third.hidden = !local;
    if (local) { third.dataset.lang = local; third.textContent = LABEL[local]; } else delete third.dataset.lang;
    seg.querySelectorAll('[data-lang]').forEach((b) => {
      b.classList.toggle('on', b.dataset.lang === current);
      b.setAttribute('aria-pressed', String(b.dataset.lang === current));
    });
  });
  applyI18n();
  if (prev !== current) onChange?.(current);
}

/**
 * Language switch "УКР | EN | <third>". `third` is the airport country's language (or null);
 * `cb(lang)` runs after the language changed, to redraw what JS has drawn.
 */
export function bindLangSwitch(third, cb) {
  onChange = cb;
  local = isLocal(third) ? third : null;
  document.querySelectorAll('[data-lang-seg]').forEach((seg) => seg.addEventListener('click', (e) => {
    const b = e.target.closest('[data-lang]');
    if (!b) return;
    localStorage.setItem('lang', b.dataset.lang);
    render();
  }));
  current = pick();
  render();
}

/** The third language changed (airport info loaded, another airport chosen on the landing). */
export function setLocalLang(third) {
  const next = isLocal(third) ? third : null;
  if (next === local) return;
  local = next;
  render();
}
