# Trend Radar — 26 октября 2026

**Метка:** `AI ANALYSIS` — открытые публикации о платформе, не метрики аккаунта Sofia.
Предыдущий радар: [2026-10-19](TREND_RADAR_2026-10-19.md).

**Оговорка по источникам.** Прямое чтение страниц из этой сессии закрыто сетевой политикой
окружения: проверялись выдачи веб-поиска, а не сами страницы.

---

## Главное за неделю: расхождение по длине снято, и это была моя ошибка чтения

Четыре радара подряд этот сигнал стоял как `CONFLICTING`: одни источники говорили про пик
на 45-60 с, другие про 7-15 с, третьи «Reels до 20 минут», четвёртые «длиннее 3 минут не
подаются неподписчикам». Я записал это как «обзоры противоречат друг другу, в том числе
сами себе».

Противоречия не было. **Числа отвечали на разные вопросы:**

- **20 минут** — потолок загрузки: записать и выложить можно столько;
- **3 минуты** — граница рекомендаций: за ней ролик не подаётся новой аудитории.

Для цели «растить подписчиков» значение имеет только вторая, потому что рост идёт из
нефолловерского охвата. Правило в playbook не меняется, но теперь оно стоит на объяснённом
механизме, а не на «источники спорят». Отдельно: публикация через Meta API ограничена, по
одному источнику, 15 минутами, а часть версий приложения всё ещё показывает старый лимит
3 минуты. Разбор бренд-роликов за январь-июнь 2026 (вторичный источник) даёт медиану 4428
просмотров у роликов длиннее 3 минут против 9000 у роликов 2-3 минут.

Сигнал переведён из `CONFLICTING` в `RESOLVED`, с прямой записью, что прежняя формулировка
была ошибкой чтения, а не свойством источников.

## Второе за неделю: платформа ищет, как давить AI-слоп

**19 октября Mosseri признал**, что ограничивать AI-контент нужно сильнее и готового решения
нет: «мы разбираемся, что делать, это непростая задача». Поводом стали жалобы авторов и
находки изданий: AI-аккаунты пересказывают материал живых людей — один фейковый комик собрал
больше 300 тысяч подписчиков на чужих шутках.

Для Sofia это не угроза, а описание среды. Давление идёт на **нераскрытый и неоригинальный**
AI, не на синтетическую личность как таковую. Любой будущий фильтр по слопу будет ловить
именно пересказ чужого — а защитная позиция уже записана в playbook: метка
`AI-generated profile`, собственный материал, никакой имитации живых людей.

Косвенное подтверждение с другой стороны: каталоги AI-инфлюенсеров на 24.10 перечисляют
профили **с меткой** и аудиторией порядка 1 млн и ~697 тысяч подписчиков. Данные каталожные,
не аудированные (`confidence: low`), но они отвечают на вопрос, который важнее точных чисел:
метка расти не мешает.

## Что не изменилось

Новых ранжирующих правил платформа не объявила. Оригинальность, Stories без нефолловерского
охвата, карусель с музыкой как путь в Reels-таб, Trial Reels как инструмент замера — всё
в силе с прошлой недели. Новых форматов не появилось, хуки не заводились: 29 хуков
на 12 форматов.

Из мелкого, отмеченного чтобы не принять за новость: награда Instagram Rings, тест «Your
Algorithm» для Reels, тест Series, AI-ассистент с подсказками идей по Reels (01.10).

## Изменения в данных

- `data/trend_radar.json`: `radar_date` → 2026-10-26. `rank-longer-reels-reach` переведён
  в `RESOLVED` с объяснением обоих чисел; добавлены `meta-ai-slop-pressure` и
  `aud-labeled-ai-personas-scale`.
- `strategy/GROWTH_PLAYBOOK.md`: версия 26.10, раздел про длину переписан под снятое
  расхождение, в раздел про AI-раскрытие добавлено, с какой стороны пришло подтверждение.

## Источники

- [How long can Instagram Reels be? 20 minutes (3 for reach) — Create Social](https://createsocial.ai/blog/how-long-can-instagram-reels-be)
- [Instagram Reels Length Limit (2026) — Exemplary](https://exemplary.ai/blog/instagram-reels-length-limit)
- [How Long Can Instagram Reels Be? 20 Min Max, 3 Min Rule — ezUGC](https://www.ezugc.ai/blog/how-long-can-instagram-reels-be)
- [Head of Instagram Says He Has No Idea How to Deal With Wave of AI Slop — Futurism](https://futurism.com/artificial-intelligence/head-instagram-no-idea-ai-slop)
- [Instagram Chief Mosseri Says Stronger AI Slop Prevention Is Needed — ALM](https://almcorp.com/news/instagram-chief-mosseri-says-stronger-ai-slop-prevention-is-needed/)
- [Instagram updates algorithm to benefit original creators — Social Media Today](https://www.socialmediatoday.com/news/instagram-updates-algorithm-to-benefit-original-creators/819016/)
- [AI Influencers: The Documented List (2026) — VerifiedHer](https://verifiedher.com/ai-influencers)
- [Trends in Social Media and Influencer Marketing: October 2026 — The Motherhood](https://www.themotherhood.com/influencer-marketing-resources-october-2026/)
- [(October 19, 2026) Instagram updates, news, and features — SocialBee](https://socialbee.com/blog/instagram-updates/)
