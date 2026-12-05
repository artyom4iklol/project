# Переработанная аналитическая записка

## Вопрос и гипотезы

Почему снижение доли доллара в валютных резервах не сопровождается сопоставимым снижением его роли на валютном рынке? H1: резервные портфели диверсифицируются; H2: сетевые эффекты, валютное фондирование и хеджирование поддерживают роль доллара как валюты-посредника; H3: рост международного оборота юаня не обязательно означает сокращение долларового посредничества. Гипотезы проверяются описательно, не причинно.

## 1. Резервные портфели

Используется один пересчитанный квартальный ряд COFER 2008Q1–2026Q2. Доля доллара снижается с 62,87% в 2008Q4 до 56,70% в 2026Q2, при росте номинального объёма с 4,62 до 7,49 трлн долл. Это не свидетельствует само по себе о продаже долларовых активов. МВФ пересчитал историю до 2000Q1 с импутацией ранее нераспределённых резервов; первые восемь лет ещё не включены в локальную выгрузку. [Методология МВФ](https://www.imf.org/en/publications/tnm/issues/2025/11/26/improving-the-analytical-usefulness-of-the-imfs-cofer-data-571706).

Индекс HHI рассчитывается как сумма квадратов долей раскрытых валютных групп в процентах. Для сопоставимости CNY включён в прочие во все годы, доли нормированы из-за округления. По единой таблице ЕЦБ HHI при текущих курсах снизился с 4378 в 2012 до 3763 в 2025 (−14,0%). Это свидетельствует о снижении концентрации раскрытых групп; объединение валют завышает истинный HHI. В отдельном сравнении используются текущие и фиксированные курсы из одной версии таблицы ЕЦБ. Остаточное изменение после поправки на валютные курсы не равно чистым покупкам: сохраняются эффекты цен бумаг, изменения выборки и другие факторы.

## 2. Валютные рынки

По сопоставимому архиву BIS, мировая доля сделок с USD выросла с 84,86% в 2010 до 89,08% в 2025. Сделка включает две валюты, поэтому сумма валютных долей равна 200%, а доли COFER и BIS имеют разные знаменатели. Участие доллара в FX-свопах согласуется с его ролью в фондировании; нельзя определить маршрут исполнения каждой сделки из агрегата BIS. Обороты измеряются за апрель каждые три года; между наблюдениями нет ежегодной статистики в данном наборе.

## 3. Китай

Годовой ряд SAFE по валютным резервам расширен в графике до 1994 г., месячные данные о золоте охватывают 2018–2026 гг. Рост стоимости золота разлагается на ценовой и количественный компоненты, а его доля рассчитывается от всех официальных резервных активов, не от COFER. Официально раскрыты только три исторические точки доли USD: 79% (1995), 58% (2014), 57% (2018). Не интерполировать; валютная структура современных резервов неизвестна. Исследование Ferranti (2023, препринт) предлагает скрытую марковскую модель по изменениям оценки резервов и курсов; это модельная оценка, а не официальные данные.

В 2010 г. объём мирового оборота юаня без пары USD/CNY составлял 2,98 млрд USD в день, в 2022 — 31,82 млрд, в 2025 — 36,16 млрд. При этом доля недолларовых пар снизилась с 6,08% в 2022 до 4,42% в 2025, поскольку общий оборот RMB рос быстрее. Расчёт: оборот CNY минус оборот USD/CNY, один раз, с единой базой net-net. Для mainland/HK используется net-gross; уровни нельзя суммировать с мировым итогом.

Расширенная статистика банков SAFE: доля долларовых внешних активов снизилась с 68,9% в конце 2019 до 49,1% в конце 2025 и 46,3% в марте 2026. Доля USD в обязательствах — с 39,1% до 18,8% и 19,3% соответственно. При этом абсолютная величина USD-активов выросла с 806,7 до 977,2 млрд USD между 2019 и мартом 2026. Это отдельный результат о банковском секторе, а не о резервах центрального банка. [CSV с источником каждой строки](data/china_banks_2019_2026.csv). Величины взяты из публикаций на соответствующие даты, возможны последующие ревизии.

## Научная основа

Рецензируемые публикации:
1. Gopinath, G., Stein, J. C. (2021). Banking, Trade, and the Making of a Dominant Currency. Quarterly Journal of Economics, 136(2), 783–830. https://doi.org/10.1093/qje/qjaa036 — комплементарность выставления счетов, безопасных активов и банковского фондирования.
2. Arslanalp, S., Eichengreen, B., Simpson-Bell, C. (2022). The Stealth Erosion of Dollar Dominance and the Rise of Nontraditional Reserve Currencies. Journal of International Economics, 138. https://www.sciencedirect.com/science/article/pii/S0022199622000885 — активная диверсификация резервов в нетрадиционные валюты.
3. Ito, H., McCauley, R. N. (2020). Currency composition of foreign exchange reserves. Journal of International Money and Finance, 102. https://www.sciencedirect.com/science/article/pii/S0261560619305832 — валютные якоря, структура торговли и долгов как факторы состава резервов.
4. Iancu, A. et al. (2022). Reserve Currencies in an Evolving International Monetary System. Open Economies Review, 33, 879–915. https://consensus.app/papers/iancu-anderson-reserve-currencies-in-an-evolving-international/w:60bc2d38-b10b-4a6f-8ee9-4b3bdaa37f55/?utm_source=chatgpt — возрастающее значение финансовых связей и инерции; запись и аннотация проверены в Consensus.
5. Eichengreen, B., Chițu, L., Mehl, A. (2016). Stability or Upheaval? The Currency Composition of International Reserves in the Long Run. IMF Economic Review, 64, 354–380. https://consensus.app/papers/eichengreen-chițu-stability-or-upheaval-the-currency-composition-of/w:d45e0158-f673-4875-aa31-61cb6a1f87fa/?utm_source=chatgpt — историческая инерция и доверие к политике; запись Consensus (online 2015).
6. On the geographical dispersion of offshore Renminbi trading: evidence from the 2019 to 2022 triennial survey (2025). Oxford Open Economics. https://doi.org/10.1093/ooec/odaf005 — рыночные и политические факторы географического распространения торговли RMB.

Рабочие документы и препринты (не приравниваются к рецензируемым статьям):
7. Lu, Y., Wang, Y. (2019). Determinants of Currency Composition of Reserves: a Portfolio Theory Approach with an Application to RMB. IMF Working Paper. https://consensus.app/papers/lu-wang-determinants-of-currency-composition-of-reserves-a/w:fb991e7a-95b1-4897-a6e2-019ab5620270/?utm_source=chatgpt — модели ликвидного и инвестиционного траншей; аннотация проверена в Consensus.
8. Ferranti, M. (2023). Estimating the Currency Composition of Foreign Exchange Reserves. SSRN. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4256980 — HMM для непрозрачных резервных портфелей, не официальная статистика.
9. BIS Working Paper 1345 (2026). Shifting forces behind RMB internationalization: evidence from the 2025 Triennial Survey. https://www.bis.org/publications/working-paper-1345-shifting-forces-behind-rmb-internationalization-evidence-2025-triennial-survey — двусторонние финансовые и торговые связи, география оборота RMB.
10. IMF (2025). Improving the Analytical Usefulness of the IMF’s COFER Data. Technical Notes and Manuals. https://www.imf.org/en/publications/tnm/issues/2025/11/26/improving-the-analytical-usefulness-of-the-imfs-cofer-data-571706 — описание пересчёта COFER.

## Ограничения и дальнейшее расширение источников

Первичные базы: IMF COFER, ECB International Role of the Euro (A1), BIS Triennial Survey, SAFE, HKEX. Найдены дополнительные источники: [HKMA RMB deposits API](https://apidocs.hkma.gov.hk/documentation/market-data-and-statistics/monthly-statistical-bulletin/banking/customer-deposits-by-type-cny/), [US Treasury TIC](https://home.treasury.gov/data/treasury-international-capital-tic-system). Их ряды, CIPS и 2000–2007 COFER пока не загружены и не использованы в расчётах. TIC не равен валютной структуре резервов: охват держателей, кастодианы и третьи страны создают расхождения. Оригинальный текст и 43 графика сохранены. [Новый атлас](atlas.html), [скрипт](render.mjs). Векторная версия рассчитана в отдельном рендерере; HSE Sans используется только если установлен, точное визуальное совпадение с viiiz2 не проверено. Полные тексты всех статей не прочитаны; ссылки и доступные аннотации служат базой для расширения обзора.
