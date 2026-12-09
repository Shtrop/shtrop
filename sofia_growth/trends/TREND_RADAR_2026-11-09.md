# Trend Radar — 9 ноября 2026

**Метка:** `AI ANALYSIS` — открытые публикации о платформе, не метрики аккаунта Sofia.
Предыдущий радар: [2026-11-02](TREND_RADAR_2026-11-02.md).

**Оговорка по источникам.** Прямое чтение страниц из этой сессии закрыто сетевой политикой
окружения: проверялись выдачи веб-поиска, а не сами страницы.

---

## Главное за неделю: размер аккаунта усиливает Reels, а не ослабляет

Правила платформы за 03-09.11 не менялись — ни одного датированного анонса. Зато нашлись
два крупных разбора с названными выборками, и один их вывод меняет расстановку приоритетов.

**По разбору Metricool и HypeAuditor: у аккаунтов меньше 1000 подписчиков Reels обгоняют
остальные форматы по охвату заметно сильнее, чем у крупных.** Это ровно размер Sofia. Вывод
неудобный, но важный: карусель с музыкой остаётся единственным доступным обходом блокера
рендера, но **поводом отложить рендер 1080×1920 она не становится** — на малом аккаунте
Reels стоят дороже, чем кажется, и обход не заменяет поверхность.

Остальные цифры из тех же разборов, с выборками:

| Что | Источник |
|---|---|
| Сохранения: медиана 35 у Reels против 37 у карусели; вовлечение почти равно (~0.55% карусель против ~0.52% Reels) | Socialinsider, 15 млн публикаций |
| У карусели в 9 раз больше сохранений, чем у одиночного фото; Reels — сильнейший формат по обнаружению | Metricool, ~24 млн публикаций |
| Средний watch time на Reels около 8.5 секунды | Metricool |

8.5 секунды — это не цель, а шкала: когда у Sofia появятся свои числа, их не с чем будет
сравнивать без такого ориентира. Сигнал `surface-format-reach-ratio` поднят до
`confidence: medium` — выборки названы, а не «по оценкам обзора».

## Что ещё отмечено

- **Тест загрузки видео до 90 минут** для отобранных авторов. На правило не влияет: граница
  рекомендаций неподписчикам остаётся на 3 минутах, и именно она определяет рост.
- **Метка AI-профиля:** формулировки прежние, новой даты enforcement нет. Платформа не
  обещает находить каждый нераскрытый профиль сразу, апелляция — через Account Status.
  Виртуальные инфлюенсеры не под запретом, обычное использование AI человеком метки не требует.
- «Your Algorithm» и Series — без изменений с прошлых радаров.

## Что не изменилось

Оригинальность, Stories без нефолловерского охвата, sends как KPI роста, 3 минуты как
граница, skip rate 60.5-65.5% как рыночная норма, карусель с музыкой и Trial Reels как два
обхода. Новых форматов не появилось, хуки не заводились: 31 хук на 13 форматов.

## Изменения в данных

- `data/trend_radar.json`: `radar_date` → 2026-11-09. `surface-format-reach-ratio` переписан
  под разборы с названными выборками и поднят до `medium`; в `rank-watch-time-total-seconds`
  добавлена шкала 8.5 с; в `rank-longer-reels-reach` отмечен тест 90 минут.
- `strategy/GROWTH_PLAYBOOK.md`: версия 09.11, в обход через карусель добавлено прямое
  предупреждение не откладывать рендер из-за него.

## Источники

- [Instagram Engagement Report: Hidden Engagement Indicators — Socialinsider](https://www.socialinsider.io/social-media-benchmarks/instagram-engagement-report)
- [Metricool's 2026 Instagram Study — Metricool](https://metricool.com/press-release-instagram-study-2026/)
- [Reels vs Carousel: Instagram Formats Compared in 2026 — Blck Alpaca](https://blckalpaca.at/en/knowledge-base/social-media/social-media-algorithms-distribution/reels-vs-carousel-instagram-formats)
- [(November 2, 2026) Instagram updates, news, and features — SocialBee](https://socialbee.com/blog/instagram-updates/)
- [Instagram Updates & News 2026 — Metricool](https://metricool.com/instagram-news/)
- [Instagram Cracks Down on AI Influencers That Pretend to Be Real — TechRepublic](https://www.techrepublic.com/article/news-instagram-ai-generated-profile-label-recommendations/)
- [Instagram Targets AI Profiles Pretending To Be Human — WERSM](https://wersm.com/instagram-ai-generated-profile-label-reach-limits/)
- [Instagram algorithm in 2026: rank signals for growth — Later](https://later.com/blog/how-instagram-algorithm-works/)
