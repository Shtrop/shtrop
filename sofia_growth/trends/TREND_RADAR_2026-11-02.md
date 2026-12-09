# Trend Radar — 2 ноября 2026

**Метка:** `AI ANALYSIS` — открытые публикации о платформе, не метрики аккаунта Sofia.
Предыдущий радар: [2026-10-26](TREND_RADAR_2026-10-26.md).

**Оговорка по источникам.** Прямое чтение страниц из этой сессии закрыто сетевой политикой
окружения: проверялись выдачи веб-поиска, а не сами страницы.

---

## Главное за неделю: правила не менялись, и это тоже результат

Ни одного изменения ранжирования за 27.10-02.11. Поиск по трём разным углам (алгоритм,
AI-профили, форматы) не дал ни одного датированного анонса платформы за эту неделю: всё,
что находится, — это пересказы апрельского правила про оригинальность, августовского про
метку AI-профиля и июньского про «Your Algorithm». Радар это и фиксирует: новизны нет,
а значит нет и повода трогать приоритеты.

Зато неделя дала одну **отмену собственного сигнала**, один рыночный ориентир и одно
короткое сезонное окно.

## Снято: «вовлечение на Reels +24.8% год к году»

Сигнал я добавил 05.10 с `confidence: low`. Проверка показала, что утверждение живёт только
как заголовок-тизер — ни разбора, ни данных под ним. Цифра снята (`FIGURE_RETRACTED`),
снятое утверждение записано рядом полем `retracted_claim`.

Что остаётся **без** цифры и не нуждается в ней: Reels — единственная поверхность Sofia,
которая вообще выходит на неподписчиков. Это следует из устройства поверхностей, а не из
динамики вовлечения.

Это вторая снятая цифра за месяц (12.10 был множитель пересылок). Вывод для процедуры:
числа из вторичных обзоров попадают в радар только с явной меткой и переживают не каждую
проверку — поэтому их и нельзя закладывать в критерии успеха.

## Добавлено: как читать собственный skip rate, когда он появится

По разбору ~140 тысяч бизнес-роликов (Socialinsider, начало 2026) средний skip rate
в первые 3 секунды держится в диапазоне **60.5-65.5%**. Данные вендорские, не платформенные
(`confidence: low` у самой цифры, сигнал в целом medium), но ориентир практический: когда
у Sofia появятся свои числа, две трети отвалившихся на третьей секунде — норма рынка,
а не катастрофа. Без такого ориентира первый же замер читался бы как провал.

Рядом: около половины видео смотрят без звука (оценка приписывается Mosseri) — текстовый
оверлей в первом кадре обязателен, это уже в playbook. И уточнение темпа: практическая
норма — 8-15 склеек на 30 секунд, подписи синхронизированы с ударами или паузами речи.

## Добавлено: сезонное аудио, окно уже открылось

Праздничные треки начали набирать Reels в последние дни октября. Окно короткое — ценность
падает к январю. Для Sofia это стыкуется с каруселью под музыку: сезонный трек даёт и
поверхность Reels-таба, и повод переслать. Два предупреждения в сигнале: по лицензированным
трекам может потребоваться проверка доступа для бизнес-аккаунта, а своё аудио под понижение
за переиспользование не попадает вообще.

Формат `fmt-seasonal-audio-window` заведён в бэклог, под него написаны два хука: 31 хук
на 13 форматов.

## Уточнено: у блокера 0 есть окно до понижения

Процедура по метке AI-профиля: аккаунт, который платформа опознала как AI-профиль без метки,
сначала получает **уведомление** и возможность поставить метку самому; апелляция идёт через
Account Status. То есть понижение не падает молча. Но ждать уведомления — значит отдать
распределение охвата на усмотрение автоматики, а метка стоит ноль.

## Что это значит про сам радар

Пятую неделю подряд внешние сигналы стабильны, а `autopilot_status.json` от студии не
появился ни разу. Полезность еженедельного радара при этом падает: правила платформы
описаны, форматы в бэклоге, а всё, что двигает дело, лежит в четырёх блокерах на стороне
владельца. Радар продолжает работать, но честная оценка такая: следующий содержательный
шаг — не очередной радар, а первые REAL-числа.

## Изменения в данных

- `data/trend_radar.json`: `radar_date` → 2026-11-02. `aud-reels-engagement-up` помечен
  `FIGURE_RETRACTED`; уточнены `rank-skip-rate`, `prod-jump-cut-cadence`,
  `aud-ai-profile-label-policy`; добавлен формат `fmt-seasonal-audio-window`.
- `data/hook_bank.json`: 31 хук на 13 форматов.
- `strategy/GROWTH_PLAYBOOK.md`: версия 02.11, в skip rate добавлен рыночный ориентир.
- `tools/trend_radar.py`: рычаги нового формата заданы явно.

## Источники

- [Instagram Reel Hooks: 6 Patterns That Win in 2026 — Creator House](https://creatorhouse.app/blog/instagram-reel-hooks-2026)
- [Instagram Reels Trends: Trending Audio This Week (2026) — SocialPilot](https://www.socialpilot.co/blog/instagram-reels-trends)
- [Instagram Trends November 2026 — mean.ceo](https://blog.mean.ceo/instagram-trends-november-2026/)
- [Instagram Cracks Down on AI Influencers That Pretend to Be Real — TechRepublic](https://www.techrepublic.com/article/news-instagram-ai-generated-profile-label-recommendations/)
- [Instagram will demote AI-generated influencers if they don't label — Engadget](https://www.engadget.com/2246914/instagram-will-demote-ai-generated-influencers-if-they-dont-clearly-label-their-account/)
- [Instagram's AI-Generated Profile Label: What Creators Need to Do Now — Miraflow](https://miraflow.ai/blog/instagram-ai-generated-profile-label-disclosure-guide-2026)
- [Control Your Instagram Reels Algorithm — About Instagram](https://about.instagram.com/blog/announcements/reels-algorithm-control)
- [Instagram Algorithm Updates 2026: Confirmed Changes & Tracker — Keywords Everywhere](https://keywordseverywhere.com/news/instagram-algorithm-updates/)
- [The 2026 Instagram Trends Creators and Marketers Are Actually Doing — Manychat](https://manychat.com/blog/instagram-trends-for-creators-2026/)
