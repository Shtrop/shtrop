# Trend Radar — 4 декабря 2026

**Метка:** `AI ANALYSIS` — открытые публикации о платформе, не метрики аккаунта Sofia.
Предыдущий радар: [2026-11-23](TREND_RADAR_2026-11-23.md).

**Окно 11 дней, а не 7.** Еженедельный прогон 30 ноября не отработал: он пришёл в сессию с
опозданием на четыре дня вместе с пятью ежедневными проверками (перезапуски воркера).
Пропуск не замазывается соседними радарами — окно этого выпуска 24.11-04.12.

**Оговорка по источникам.** Прямое чтение страниц из этой сессии недоступно: проверялись
выдачи веб-поиска, а не сами страницы. Первоисточник Meta по главному событию недели не
проверен — сошлись несколько независимых изданий, что даёт `medium`, а не `high`.

---

## Главное: раскрытие публикаций стало механикой и накрыло фото

Радар 16 ноября записал, что раскрытий два — метка профиля и `AI info` на каждую публикацию,
— и оставил открытым вопрос: нужна ли метка изображениям. **2 декабря вопрос закрылся, и не
в нашу пользу.**

Требование распространено на **фотореалистичные изображения** наравне с реалистичным видео и
аудио. Критерий сформулирован прямо: если контент можно разумно принять за реальное фото,
видео или запись — нужна метка. И у требования появилась названная цена:

| Что происходит | Следствие |
|---|---|
| Публикация без метки опознана платформой | Исключается из рекомендаций **новой аудитории**, автор получает уведомление |
| Автор поставил метку | Право на рекомендации возвращается |
| Метка поставлена сразу | Дистрибуция **не** снижается |
| Платформа ошиблась | Есть запрос на пересмотр |
| **Рецидив** | Рекомендаций лишается **весь профиль, включая публикации с меткой** |

Исключения названы: мультфильмы, анимация, цифровой арт, незначительные AI-правки.

**Почему это важнее всего остального в этом выпуске.** Пункт 0а в playbook был записан как
забота про Reels: «видео фотореалистичное, голос синтезирован». Reels у Sofia нет ни одного.
Зато есть 70 фактических публикаций — **17 фото и 53 Stories, и это фотореалистичный AI**.
То есть требование касается не будущего пайплайна, а работающего. А рецидивная санкция
делает его однородным с нулевым блокером: оба выключают рекомендации на уровне профиля,
только метка профиля — за нераскрытую персону, а эта — за нераскрытые публикации.

Отдельно, по документации интеграторов (не по объявлению платформы): переключатель метки
есть у одиночного фото, одиночного видео, Reels, Stories и карусели, причём у карусели метка
ставится на карусель целиком. **Два раскрытия ставятся отдельно**: переключатель на
публикации не включает метку профиля, а метка профиля не раскрывает публикацию. Чего
источники по-прежнему не говорят: где именно метка отображается внутри Reel.

Вывод для процесса не «не забыть», а «поставить до отправки»: цена ошибки теперь не одна
публикация, а профиль.

## Второе: платформа тянется к длинному видео

Сообщается (объявление 26.10, сначала Бразилия, затем часть авторов в США): формат
**Features** — горизонтальное видео до 90 минут, и **Clips as Reels** — связка до восьми
Reels, ведущих зрителя к полному видео. Масштаб теста источники называют по-разному, от
«небольшого теста в США» до «десятков тысяч авторов»; первоисточника не нашлось,
`confidence: low`.

Для Sofia это сейчас не применимо и в бэклог не идёт: граница рекомендаций в 3 минуты не
отменена, нефолловерский охват идёт через неё, а у студии нет даже вертикального рендера
1080×1920. Записано, чтобы не принять за смену правил ранжирования — и чтобы отследить, если
связка Clips окажется путём к нефолловерской поверхности.

## Что не изменилось

Ни одного подтверждённого изменения ранжирования за окно: watch time, sends per reach и
likes per reach остаются той же тройкой, оригинальность — условием допуска, граница
3 минуты — в силе, Stories по-прежнему без нефолловерского охвата, карусель с музыкой и
Trial Reels — те же два обхода блокера рендера. Правило по аудио от 23.11 (своё или
библиотека платформы) не менялось. Новых форматов не появилось, хуки не заводились:
31 хук на 13 форматов.

Из мелкого, отмеченного чтобы не принять за новость: теги товаров Amazon в Reels и ленте,
Series с кнопкой «Watch Next», Live Boost, добавление отмеченных публикаций в сетку профиля,
Edits на десктопе с Effect Builder.

## Изменения в данных

- `data/trend_radar.json`: `radar_date` → 2026-12-04, `window_days` → 11.
  `policy-per-post-ai-disclosure` переписан под сдвиг 02.12: охват фотореалистичных
  изображений, механика санкции, рецидив на весь профиль, снятое расхождение про AI-правку,
  `impact_on_sofia: critical`. В `aud-ai-profile-label-policy` добавлено, что два раскрытия
  независимы и одно другое не включает. Добавлен `surface-long-form-features`
  (`confidence: low`).
- `strategy/GROWTH_PLAYBOOK.md`: версия 04.12, пункт 0а переписан целиком.
- `data/hook_bank.json` не менялся: новых форматов за окно не появилось.

## Источники

- [AI-Generated Photos That Look Real Now Require a Label on Instagram — PetaPixel](https://petapixel.com/2026/12/03/ai-generated-photos-that-look-real-now-require-a-label-on-instagram/)
- [Instagram Drops Unlabeled Realistic AI Photos, Video and Audio From Recommendations — VP Land](https://www.vp-land.com/stories/instagram-drops-unlabeled-realistic-ai-photos-video-and-audio-from-recommendations)
- [Instagram Makes Labels Mandatory for Realistic AI Photos, Limits Unlabeled Reach — FreeYork](https://freeyork.org/technology/instagram-ai-photo-labels/)
- [Instagram Stops Recommending Unlabelled Realistic AI Posts — The Keyword](https://www.thekeyword.co/news/instagram-ai-label-recommendations)
- [Instagram AI Label Rules: What Loses Reach and What Doesn't — Geekblog](https://geekblog.net/ai-software/instagram-ai-label-rules-realistic-ai-content-recommendations/)
- [How to disclose AI-generated content on Instagram (posts, Reels, Stories) — Kompozy](https://kompozy.io/how-to/disclose-ai-content-on-instagram)
- [Instagram API: AI content label scope — Ayrshare docs](https://www.ayrshare.com/docs/apis/post/social-networks/instagram)
- [Instagram Features and Clips as Reels Explained (2026) — Plumefy](https://plumefy.com/blog/instagram-features-long-form-video-explained)
- [Instagram tests 90-minute videos as short-form platforms reverse course on length — Social Day](https://socialday.live/features/instagram-tests-90-minute-videos-as-short-form-platforms-reverse-course-on)
- [(December 2, 2026) Instagram updates, news, and features — SocialBee](https://socialbee.com/blog/instagram-updates-news-features/)
- [Instagram Updates & News 2026 — Metricool](https://metricool.com/instagram-news/)
