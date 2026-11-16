# Trend Radar — 16 ноября 2026

**Метка:** `AI ANALYSIS` — открытые публикации о платформе, не метрики аккаунта Sofia.
Предыдущий радар: [2026-11-09](TREND_RADAR_2026-11-09.md).

**Оговорка по источникам.** Прямое чтение страниц из этой сессии закрыто сетевой политикой
окружения: проверялись выдачи веб-поиска, а не сами страницы.

---

## Главное за неделю: раскрытий два, а радар держал только одно

Правила ранжирования за 10-16.11 не менялись. Зато нашёлся **пробел в самом playbook**,
и он не про охват, а про допуск.

Радар с августа ведёт метку уровня **аккаунта** — `AI-generated profile`. Это не всё.
По собственному объявлению Meta автор **обязан** использовать инструмент раскрытия при
публикации органического контента с фотореалистичным видео или реалистично звучащим аудио,
созданным или изменённым цифрово. Метка называется `AI info`, за отсутствие раскрытия
заявлены возможные санкции, и платформа ставит её сама по сигналам AI-инструментов.

**Под это попадает каждый Reel Sofia:** видео фотореалистичное, голос синтезирован.
То есть раскрытий два, они независимы, и метка профиля второе не заменяет:

| Уровень | Что | Когда ставится |
|---|---|---|
| Аккаунт | `AI-generated profile` | один раз в настройках профиля |
| Публикация | `AI info` через инструмент раскрытия | при каждой публикации |

Чего открытые источники **не** подтверждают: где именно метка показывается внутри Reel
(единственный источник про показ в начале видео — слабый блог), и нужна ли метка для
изображений, только отредактированных AI — тут источники расходятся. Поэтому в playbook
записано: проверить в Help Center до первой публикации и внести шаг раскрытия в чек-лист
публикации, а не вспоминать о нём на последнем шаге.

Это не рост, а допуск: пропущенное раскрытие — заявленный риск санкций на той же
поверхности, которую мы пытаемся открыть.

## Второе: раскрытие в рекламе — уже юридическое требование

Сообщается, что с **9 июня 2026** в штате Нью-Йорк действует требование раскрывать
использование AI-исполнителей в рекламе, со штрафами; рекомендации FTC по эндорсменту, по
тем же сообщениям, распространяются и на синтетических эндорсеров. Источники вторичные
(`confidence: low`), юридическую проверку сигнал не заменяет.

Для Sofia это пока не про рост, а про монетизацию: при первой же платной интеграции
раскрытие перестаёт быть репутационным выбором. Вывод в playbook — шаблон brand-интеграции
писать с раскрытием сразу, а не переделывать после первой сделки.

## Фон недели подтверждает ту же позицию

WIRED нашла больше двух десятков AI-аккаунтов, писавших пользователям в личные сообщения;
отдельно разобран случай AI-персоны, обманувшей сотни тысяч подписчиков. Давление идёт на
**скрытую** синтетическую личность. Раскрытая персона от этих историй выигрывает: на фоне
обмана заявленность становится отличительным признаком, а не оправданием.

## Что не изменилось

Границы 3 минуты, sends как KPI роста, Stories без нефолловерского охвата, Reels важнее на
малом аккаунте, карусель с музыкой и Trial Reels как два обхода блокера рендера, skip rate
60.5-65.5% как норма. Новых форматов не появилось, хуки не заводились: 31 хук на 13 форматов.

## Изменения в данных

- `data/trend_radar.json`: `radar_date` → 2026-11-16. Добавлены `policy-per-post-ai-disclosure`
  и `aud-synthetic-performer-law`; в `aud-ai-disclosure-trust` добавлен контекст недели.
- `strategy/GROWTH_PLAYBOOK.md`: версия 16.11. В приоритет рычагов добавлен пункт 0а —
  раскрытие каждой публикации; в раздел позиционирования добавлены шаг раскрытия на каждую
  публикацию и требование писать шаблон brand-интеграции с раскрытием.

## Источники

- [Instagram AI disclosure policy: What to label + how — Hootsuite](https://blog.hootsuite.com/ai-disclosure-policy-for-instagram/)
- [When you have to label AI-generated content: Instagram, TikTok, YouTube, LinkedIn and the EU in 2026 — Postora](https://www.postora.org/blog/ai-generated-content-labels-social-media-2026)
- [Instagram AI Content Policy 2026: Meta's Rules for AI Creators — Mintface](https://mintface.ai/blog/instagram-ai-content-policy-2026)
- [AI Influencer Disclosure Requirements 2026: Every Platform in One Table — Mintface](https://mintface.ai/blog/ai-influencer-disclosure-requirements-2026)
- [Instagram cracks down on AI influencers pretending to be real people — Gulf News](https://gulfnews.com/technology/media/instagram-cracks-down-on-ai-influencers-pretending-to-be-real-people-1.500659801)
- [An AI-generated food blogger tricked his followers into buying his recipes — Walesun](https://www.walesun.com/politics/an-ai-generated-food-blogger-tricked-his-followers-into-buying-his-recipes/)
- [Instagram cuts reach for undisclosed AI profiles — Social Day](https://socialday.live/features/instagram-cuts-reach-for-undisclosed-ai-profiles-as-deception-undermines-trust)
- [Instagram Updates & News 2026 — Metricool](https://metricool.com/instagram-news/)
