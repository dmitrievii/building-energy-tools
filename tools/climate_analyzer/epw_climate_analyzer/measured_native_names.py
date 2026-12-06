"""Localized presentation of published native observations.

Explicit source vocabulary, not a physical equivalence or conversion registry.
Terms, depths, thresholds, dates, climatological statistics and source IDs
remain distinct. Unknown vocabulary is reported by the localization census;
never translate by guessing the meaning of a provider code.
"""
import re

LANGS=("en","de","es","ru")

def _dictionary(text):
    return {k:tuple(v) for k,*v in (line.split("|") for line in text.strip().splitlines())}

# Source German title -> (English, Spanish, Russian). German is the actual
# original title and stays available even when a localized title is used.
AT_BASE=_dictionary("""
Lufttemperatur 2m|Air temperature at 2 m|Temperatura del aire a 2 m|Температура воздуха на высоте 2 м
Lufttemperatur 5cm|Air temperature at 5 cm|Temperatura del aire a 5 cm|Температура воздуха на высоте 5 см
Lufttemperatur Beton 0cm|Air temperature at concrete surface (0 cm)|Temperatura del aire en superficie de hormigón (0 cm)|Температура воздуха у поверхности бетона (0 см)
Relative Feuchte aus Feuchttemperatur|Relative humidity derived from wet-bulb temperature|Humedad relativa calculada a partir de temperatura húmeda|Относительная влажность по температуре влажного термометра
Relative Feuchte|Relative humidity|Humedad relativa|Относительная влажность
Absolute Feuchte|Absolute humidity|Humedad absoluta|Абсолютная влажность
Dampfdruck|Water vapour pressure|Presión de vapor de agua|Парциальное давление водяного пара
Luftdruck|Station air pressure|Presión atmosférica de estación|Атмосферное давление на станции
Reduzierter Luftdruck|Reduced air pressure (provider method)|Presión reducida (método del proveedor)|Приведённое давление (методика поставщика)
Bewölkungsmenge|Cloud cover|Cobertura nubosa|Облачность
Bewölkungsdichte|Cloud density (reported category)|Densidad de nubosidad (categoría)|Плотность облачности (категория)
Windrichtung|Wind direction|Dirección del viento|Направление ветра
Windstärke|Wind force|Fuerza del viento|Сила ветра
Windgeschwindigkeit|Wind speed|Velocidad del viento|Скорость ветра
Erdbodenzustand|Ground surface condition|Estado de la superficie del suelo|Состояние поверхности грунта
Sichtweite|Visibility|Visibilidad|Дальность видимости
Globalstrahlung|Global solar radiation|Radiación solar global|Суммарная солнечная радиация
Himmelsstrahlung|Diffuse sky radiation|Radiación difusa del cielo|Рассеянная солнечная радиация
Sonnenscheindauer|Sunshine duration|Duración de insolación|Продолжительность солнечного сияния
Niederschlag|Precipitation depth|Precipitación|Количество осадков
Niederschlagsart|Precipitation type|Tipo de precipitación|Вид осадков
Niederschlagssumme|Precipitation total|Precipitación total|Суммарное количество осадков
Niederschlagsdauer|Precipitation duration|Duración de precipitación|Продолжительность осадков
Gesamtschneehöhe|Total snow depth|Espesor total de nieve|Общая высота снежного покрова
Neuschneehöhe|Fresh snow depth|Espesor de nieve reciente|Высота свежевыпавшего снега
Schneeart|Snow type|Tipo de nieve|Вид снега
Taupunkttemperatur|Dew-point temperature|Temperatura de rocío|Температура точки росы
Feuchttemperatur|Wet-bulb temperature|Temperatura de bulbo húmedo|Температура влажного термометра
Äquivalenttemperatur|Equivalent temperature|Temperatura equivalente|Эквивалентная температура
Effektivtemperatur|Effective temperature|Temperatura efectiva|Эффективная температура
Enthalpie|Enthalpy|Entalpía|Энтальпия
Mischungsverhältnis|Mixing ratio|Razón de mezcla|Отношение смеси
""")

AT_DIRECT=_dictionary("""
Maximale Windgeschwindigkeit (Spitzenböe)|Peak wind gust|Ráfaga máxima|Максимальный порыв ветра
Windrichtung zur Spitzenböe|Direction of peak gust|Dirección de ráfaga máxima|Направление максимального порыва
Windgeschwindigkeit 10m, vektorieller Mittelwert|Vector-mean wind speed at 10 m|Velocidad vectorial media del viento a 10 m|Векторная средняя скорость ветра на высоте 10 м
Windgeschwindigkeit 10m, arithmetischer Mittelwert|Arithmetic mean wind speed at 10 m|Velocidad media aritmética del viento a 10 m|Средняя арифметическая скорость ветра на высоте 10 м
Windrichtung 360° Mittelwert|Mean wind direction (360°)|Dirección media del viento (360°)|Среднее направление ветра (360°)
Zeitpunkt der maximalen Windgeschwindigkeit (Spitzenböe)|Time of peak wind gust|Hora de ráfaga máxima|Время максимального порыва ветра
Sturm Indikator|Storm indicator|Indicador de tormenta de viento|Индикатор шторма
Schwerer Sturm Indikator|Severe storm indicator|Indicador de tormenta de viento intensa|Индикатор сильного шторма
Gewitter Indikator|Thunderstorm indicator|Indicador de tormenta eléctrica|Индикатор грозы
Glatteis Indikator|Glaze ice indicator|Indicador de hielo liso|Индикатор гололёда
Nebel Indikator|Fog indicator|Indicador de niebla|Индикатор тумана
Raureif Indikator|Rime indicator|Indicador de cencellada|Индикатор изморози
Reif Indikator|Hoarfrost indicator|Indicador de escarcha|Индикатор инея
Tau Indikator|Dew indicator|Indicador de rocío|Индикатор росы
Relative Feuchte Mittelwert aus Feuchttemperatur|Mean relative humidity derived from wet-bulb temperature|Humedad relativa media calculada a partir de temperatura húmeda|Средняя относительная влажность по температуре влажного термометра
Gradtagszahl (20/12)|Heating degree days (20/12)|Grados-día de calefacción (20/12)|Градусо-сутки отопления (20/12)
Sonnenscheindauer Monatsauswertung zum Anteil an effektiv möglicher|Monthly relative sunshine duration (share of possible sunshine)|Insolación mensual relativa (proporción de insolación posible)|Относительная продолжительность солнечного сияния за месяц (доля возможной)
Niederschlagsumme fest|Solid precipitation total|Precipitación sólida total|Суммарное количество твёрдых осадков
Niederschlag Anteil % fest|Solid precipitation fraction|Fracción de precipitación sólida|Доля твёрдых осадков
Windstille Anzahl der Termine|Number of calm observation terms|Número de observaciones de calma|Количество сроков наблюдения со штилем
Termine mit Calmen|Number of calm observation terms|Número de observaciones de calma|Количество сроков наблюдения со штилем
Eistage|Ice days|Días de hielo|Дни с отрицательной максимальной температурой
Frosttage|Frost days|Días de helada|Дни с заморозками
Sommertage|Summer days|Días de verano|Летние дни
Tropentage|Tropical days|Días tropicales|Тропические дни
Gewittertage|Thunderstorm days|Días de tormenta eléctrica|Дни с грозой
Heitere Tage|Clear days|Días despejados|Ясные дни
Trübe Tage|Overcast days|Días cubiertos|Пасмурные дни
Schönwettertage|Fair-weather days|Días de buen tiempo|Дни с хорошей погодой
Etwas schwüle Tage|Moderately sultry days|Días moderadamente bochornosos|Умеренно душные дни
Schwüle Tage|Sultry days|Días bochornosos|Душные дни
Heiztage (20/12)|Heating days (20/12)|Días de calefacción (20/12)|Дни отопления (20/12)
Tage mit Graupel|Days with graupel|Días con granizo blando|Дни со снежной крупой
Tage mit Hagel|Days with hail|Días con granizo|Дни с градом
Tage mit Nebel|Days with fog|Días con niebla|Дни с туманом
Tage mit Raureif|Days with rime|Días con cencellada|Дни с изморозью
Tage mit Reif|Days with hoarfrost|Días con escarcha|Дни с инеем
Tage mit Schneedecke|Days with snow cover|Días con cubierta de nieve|Дни со снежным покровом
Tage mit geschlossener Schneedecke|Days with continuous snow cover|Días con cubierta de nieve continua|Дни со сплошным снежным покровом
Tage mit Schneefall|Days with snowfall|Días con nevada|Дни со снегопадом
Tage mit Schneefall und Regen|Days with snowfall and rain|Días con nevada y lluvia|Дни со снегопадом и дождём
Tage mit strengem Frost|Days with severe frost|Días con helada intensa|Дни с сильным морозом
Tage mit Tau|Days with dew|Días con rocío|Дни с росой
Sonnenscheindauer Tage ohne Sonnenschein|Days without sunshine|Días sin insolación|Дни без солнечного сияния
Ende der am längsten andauernden Schneedecke|End of longest continuous snow-cover period|Fin del período más largo de cubierta de nieve|Конец самого продолжительного периода снежного покрова
Beginn der am längsten andauernden Schneedecke|Start of longest continuous snow-cover period|Inicio del período más largo de cubierta de nieve|Начало самого продолжительного периода снежного покрова
Ende der Vegetationsperiode|End of growing season|Fin del período vegetativo|Конец вегетационного периода
Beginn der Vegetationsperiode|Start of growing season|Inicio del período vegetativo|Начало вегетационного периода
Tag des ersten Erdbodenzustands 3|Date of first ground condition code 3|Fecha del primer estado del suelo código 3|Дата первого состояния грунта с кодом 3
Tag des letzten Erdbodenzustands 3|Date of last ground condition code 3|Fecha del último estado del suelo código 3|Дата последнего состояния грунта с кодом 3
Tag des ersten Reifs|Date of first hoarfrost|Fecha de la primera escarcha|Дата первого инея
Tag des letzten Reifs|Date of last hoarfrost|Fecha de la última escarcha|Дата последнего инея
Tag der ersten Schneedecke|Date of first snow cover|Fecha de la primera cubierta de nieve|Дата первого снежного покрова
Tag der letzten Schneedecke|Date of last snow cover|Fecha de la última cubierta de nieve|Дата последнего снежного покрова
Tag des ersten Schneefalls|Date of first snowfall|Fecha de la primera nevada|Дата первого снегопада
Tag des letzten Schneefalls|Date of last snowfall|Fecha de la última nevada|Дата последнего снегопада
""")

AT_SUFFIX=_dictionary("""
Mittelwert|mean|media|среднее
Maximalwert|maximum|máximo|максимум
Minimalwert|minimum|mínimo|минимум
absoluter Maximalwert|absolute maximum|máximo absoluto|абсолютный максимум
absoluter Minimalwert|absolute minimum|mínimo absoluto|абсолютный минимум
Mittelwert der Maximalwerte|mean of maxima|media de máximos|среднее максимумов
Mittelwert der Minimalwerte|mean of minima|media de mínimos|среднее минимумов
Mittelwert aus Termin- und Extremwerten|mean of scheduled observations and extrema|media de observaciones a horas fijas y extremos|среднее срочных наблюдений и экстремумов
Minimalwert aller Nachtminimalwerte|minimum of nightly minima|mínimo de mínimas nocturnas|минимум ночных минимумов
Mittelwert aller Nachtminimalwerte|mean of nightly minima|media de mínimas nocturnas|среднее ночных минимумов
Minimalwert der Minimalwerte|minimum of minima|mínimo de mínimos|минимум минимумов
Tag Maximalwert|date of maximum|fecha del máximo|дата максимума
Tag Minimalwert|date of minimum|fecha del mínimo|дата минимума
Tag des Maximalwertes|date of maximum|fecha del máximo|дата максимума
Tag des Minimalwertes|date of minimum|fecha del mínimo|дата минимума
Tag des absoluten Nachtminimums|date of absolute nightly minimum|fecha del mínimo nocturno absoluto|дата абсолютного ночного минимума
Nachtminimum (18 UTC Vortag bis 6 UTC)|night minimum (18 UTC previous day to 06 UTC)|mínimo nocturno (18 UTC del día anterior a 06 UTC)|ночной минимум (18 UTC предыдущих суток — 06 UTC)
24h Summe|24-hour total|total de 24 h|сумма за 24 часа
12h Summe|12-hour total|total de 12 h|сумма за 12 часов
24h|24-hour|24 h|за 24 часа
12h|12-hour|12 h|за 12 часов
Monatssumme|monthly total|total mensual|месячная сумма
Summe|total|total|сумма
Summe der 24h-Summen|sum of 24-hour totals|suma de totales de 24 h|сумма 24-часовых сумм
Summe der 12h Summen, 18-6 UTC|sum of 12-hour totals, 18–06 UTC|suma de totales de 12 h, 18–06 UTC|сумма 12-часовых сумм, 18–06 UTC
Summe der 12h Summen, 6-18 UTC|sum of 12-hour totals, 06–18 UTC|suma de totales de 12 h, 06–18 UTC|сумма 12-часовых сумм, 06–18 UTC
Schneepegelmessung|automatic snow gauge|medición automática|автоматическое измерение
Handmessung|manual observation|medición manual|ручное измерение
""")

DIRECTIONS=_dictionary("""
Ost|east|este|восточное
Nord|north|norte|северное
Nordost|northeast|noreste|северо-восточное
Nordwest|northwest|noroeste|северо-западное
Süd|south|sur|южное
Südost|southeast|sureste|юго-восточное
Südwest|southwest|suroeste|юго-западное
West|west|oeste|западное
""")

def _join(base,qual):
    return tuple(a+" — "+b for a,b in zip(base,qual))

def _bounds(s):
    # Only numbers, explicit comparison operators, source units and "and"/
    # "to". Never infer boundary inclusivity or alter a provider threshold.
    s=s.strip().replace(",",".")
    if not re.fullmatch(r"[-+0-9. <>=°Ccmkhm/]+(?:\s+(?:und|bis)\s+[-+0-9. <>=°Ccmkhm/]+)?",s):
        return None
    s=re.sub(r"\s+"," ",s)
    return (s.replace(" und "," and ").replace(" bis "," to "),
            s.replace(" und "," y ").replace(" bis "," a "),
            s.replace(" und "," и ").replace(" bis "," – "))

def _at_event(title):
    # Source labels with threshold classes. Work from the actual title;
    # e.g. monthly and annual precipitation class indices differ.
    for pattern,head in (
        (r"Windgeschwindigkeit Tage (.+)",("Days with wind speed","Días con velocidad del viento","Дни со скоростью ветра")),
        (r"Niederschlag Tage (.+)",("Days with precipitation","Días con precipitación","Дни с осадками")),
        (r"Tage mit Niederschlag (.+)",("Days with precipitation","Días con precipitación","Дни с осадками")),
        (r"Tage mit Niederschlagsmenge (?:von )?(.+)",("Days with precipitation","Días con precipitación","Дни с осадками")),
        (r"Tage (?:Gesamtschneehöhe|mit Schneehöhen) (.+)",("Days with snow depth","Días con espesor de nieve","Дни с высотой снежного покрова")),
        (r"Sichtweite (.+)",("Visibility observation count","Número de observaciones de visibilidad","Количество наблюдений дальности видимости")),
        (r"Sonnenscheindauer Tage (.+)",("Days with sunshine duration","Días con duración de insolación","Дни с продолжительностью солнечного сияния")),
        (r"Windstärke: Tage mit Windstärke (.+) Beaufort",("Days with wind force (Beaufort)","Días con fuerza del viento (Beaufort)","Дни с силой ветра (Бофорт)")),
        (r"Tage mit mittlerer Lufttemperatur (?:von )?(.+)",("Days with mean air temperature","Días con temperatura media del aire","Дни со средней температурой воздуха")),
        (r"Tage mit Lufttemperaturmaximalwert (.+?)(?: \(.*\))?",("Days with maximum air temperature","Días con temperatura máxima del aire","Дни с максимальной температурой воздуха")),
        (r"Tage mit Lufttemperaturminimalwert (.+?)(?: \(.*\))?",("Days with minimum air temperature","Días con temperatura mínima del aire","Дни с минимальной температурой воздуха")),
    ):
        m=re.fullmatch(pattern,title)
        if m:
            bound=_bounds(m[1])
            if bound:return _join(head,bound)
    m=re.fullmatch(r"Lufttemperatur 2m Tage(?: mit)? (.+)",title)
    if m:
        raw=m[1]
        terms=("24-hour mean","media de 24 h","средняя за 24 ч")
        # Translate the explicit variable inside the inequality, not its
        # direction or endpoint. No arithmetic inference.
        if "24-Stunden-Mittelwert" in raw:
            check=_bounds(raw.replace("24-Stunden-Mittelwert","0"))
            if check:
                return tuple(a+" — "+re.sub(r"\s+"," ",raw.replace("24-Stunden-Mittelwert",b)) for a,b in zip(
                    ("Days by air temperature at 2 m","Días por temperatura del aire a 2 m","Дни по температуре воздуха на высоте 2 м"),terms))
    m=re.fullmatch(r"(?:Windrichtung (.+) Anzahl der Termine|Termine mit Winddrichtung (.+))",title)
    if m and (m[1] or m[2]) in DIRECTIONS:
        return _join(("Number of wind observations","Número de observaciones del viento","Количество наблюдений ветра"),DIRECTIONS[m[1] or m[2]])
    m=re.fullmatch(r"Tag des (ersten|letzten) Frosts \((.+)\)",title)
    if m and _bounds(m[2]):
        first=m[1]=="ersten"
        return _join(("Date of first frost" if first else "Date of last frost","Fecha de primera helada" if first else "Fecha de última helada","Дата первого заморозка" if first else "Дата последнего заморозка"),_bounds(m[2]))
    m=re.fullmatch(r"(Erster|Letzter) Tag mit Erdbodenminimumstemperatur (.+)",title)
    if m and _bounds(m[2]):
        first=m[1]=="Erster"
        return _join(("First date with minimum ground temperature" if first else "Last date with minimum ground temperature","Primera fecha con temperatura mínima del suelo" if first else "Última fecha con temperatura mínima del suelo","Первая дата с минимальной температурой грунта" if first else "Последняя дата с минимальной температурой грунта"),_bounds(m[2]))
    return None

def at_names(title):
    """Return all four labels or None for unknown source vocabulary."""
    title=" ".join(str(title).split())
    translated=AT_DIRECT.get(title) or _at_event(title)
    if not translated:
        term=re.search(r"(?: zum Beobachtungstermin| zum Beobachtungtermin| zum Termin| Termin) (III|II|I)$",title)
        main=title[:term.start()] if term else title
        base=None
        depth=re.match(r"Erdbodentemperatur\s+-?(\d+)\s*cm\b",main)
        if depth:
            d=depth[1]
            base=(f"Ground temperature at {d} cm depth",f"Temperatura del suelo a {d} cm de profundidad",f"Температура грунта на глубине {d} см")
            rest=main[depth.end():].strip(" ,")
        else:
            for prefix in sorted(AT_BASE,key=len,reverse=True):
                if main==prefix or main.startswith(prefix+" ") or main.startswith(prefix+","):
                    base=AT_BASE[prefix];rest=main[len(prefix):].strip(" ,");break
        if base:
            if rest and rest not in AT_SUFFIX:return None
            translated=_join(base,AT_SUFFIX[rest]) if rest else base
            if term:
                i=term[1]
                translated=_join(translated,(f"observation term {i}",f"término de observación {i}",f"срок наблюдения {i}"))
    if translated:return (translated[0],title,translated[1],translated[2])
    return None

# MeteoSwiss publishes English and German descriptions. Localize the exact
# English dictionary vocabulary to Spanish and Russian rather than using
# generic labels that erase e.g. homogeneous normals, gust duration or season.
CH_BASE=_dictionary("""
Air temperature 2 m above ground|Temperatura del aire a 2 m|Температура воздуха на высоте 2 м
Air temperature at surface|Temperatura del aire en superficie|Температура воздуха у поверхности
Atmospheric pressure at barometric altitude (QFE)|Presión a la altitud barométrica (QFE)|Атмосферное давление на барометрической высоте (QFE)
Atmospheric pressure reduced to sea level according to standard atmosphere (QNH)|Presión reducida al nivel del mar según atmósfera estándar (QNH)|Давление, приведённое к уровню моря по стандартной атмосфере (QNH)
Chill temperature|Temperatura de sensación térmica por frío|Температура с учётом ветрового охлаждения
Cooling Degree Day (CDD)|Grados-día de refrigeración (CDD)|Градусо-сутки охлаждения (CDD)
Foehn index|Índice de foehn|Индекс фёна
Fresh snow|Nieve reciente|Свежевыпавший снег
Frost days (minimum lower than 0 degrees C)|Días de helada (mínima < 0 °C)|Дни с заморозками (минимум < 0 °C)
Geopotential height of the 700 hPA level|Altura geopotencial del nivel de 700 hPa|Геопотенциальная высота уровня 700 гПа
Geopotential height of the 850 hPA level|Altura geopotencial del nivel de 850 hPa|Геопотенциальная высота уровня 850 гПа
Global radiation|Radiación solar global|Суммарная солнечная радиация
Gust peak (one second)|Ráfaga máxima (1 s)|Максимальный порыв ветра (1 с)
Gust peak (three seconds)|Ráfaga máxima (3 s)|Максимальный порыв ветра (3 с)
Heat days (maximum 30 degrees C or higher)|Días calurosos (máxima ≥ 30 °C)|Жаркие дни (максимум ≥ 30 °C)
Heating degrees (ATD12/12)|Grados de calefacción (ATD12/12)|Градусы отопления (ATD12/12)
Heating degrees (HGT12/20)|Grados de calefacción (HGT12/20)|Градусы отопления (HGT12/20)
Hydrologic registration (hydrologic balance, R-ETS)|Registro hidrológico (balance R-ETS)|Гидрологический баланс (R-ETS)
Ice days (maximum lower than 0 degrees C)|Días de hielo (máxima < 0 °C)|Дни с отрицательной максимальной температурой (< 0 °C)
Longwave outgoing radiation|Radiación saliente de onda larga|Исходящее длинноволновое излучение
Precipitation|Precipitación|Осадки
Reference evaporation from FAO|Evaporación de referencia FAO|Эталонное испарение FAO
Shortwave reflected radiation|Radiación reflejada de onda corta|Отражённое коротковолновое излучение
Snow depth|Espesor de nieve|Высота снежного покрова
Summer days (maximum 25 degrees C or higher)|Días de verano (máxima ≥ 25 °C)|Летние дни (максимум ≥ 25 °C)
Sunshine duration|Duración de insolación|Продолжительность солнечного сияния
Tropical nights|Noches tropicales|Тропические ночи
Vapour pressure 2 m above ground|Presión de vapor a 2 m|Давление водяного пара на высоте 2 м
Very hot days|Días muy calurosos|Очень жаркие дни
Wind speed scalar|Velocidad escalar del viento|Скалярная скорость ветра
Wind speed vectorial|Velocidad vectorial del viento|Векторная скорость ветра
""")
CH_DIRECT=_dictionary("""
Longest sequence of dry days (daily total precipitation < 1 mm) of the year, homogeneous|Secuencia anual más larga de días secos (precipitación diaria < 1 mm), homogénea|Наибольшая годовая последовательность сухих дней (суточные осадки < 1 мм), однородный ряд
Maximum number of consecutive days per year with precipitation>=1mm|Número máximo anual de días consecutivos con precipitación ≥ 1 mm|Максимальное годовое число последовательных дней с осадками ≥ 1 мм
Number of days in a month when precipitation was >= 1mm|Número mensual de días con precipitación ≥ 1 mm|Число дней в месяце с осадками ≥ 1 мм
Number of days in a year when precipitation was >= 1mm|Número anual de días con precipitación ≥ 1 mm|Число дней в году с осадками ≥ 1 мм
""")
CH_QUAL=_dictionary("""
current value|valor actual|текущее значение
daily value|valor diario|суточное значение
hour value|valor horario|часовое значение
maximum|máximo|максимум
daily total 6 UTC - 6 UTC following day|total diario de 06 UTC a 06 UTC del día siguiente|суточная сумма с 06 UTC до 06 UTC следующих суток
annual total of the daily merasurements|total anual de mediciones diarias|годовая сумма суточных измерений
monthly total of the daily measurements|total mensual de mediciones diarias|месячная сумма суточных измерений
total from August to July|total de agosto a julio|сумма с августа по июль
annual mean from August to July|media anual de agosto a julio|среднее с августа по июль
number of days in a month with measurable fresh snow|número mensual de días con nieve reciente medible|число дней в месяце с измеримым свежим снегом
number of days in a year with measurable fresh snow|número anual de días con nieve reciente medible|число дней в году с измеримым свежим снегом
number of days in a year with measurable fresh snow, total from August to July|número de días con nieve reciente medible de agosto a julio|число дней с измеримым свежим снегом с августа по июль
number of days in a month with measurable snow|número mensual de días con nieve medible|число дней в месяце с измеримым снегом
number of days in a year with measurable snow|número anual de días con nieve medible|число дней в году с измеримым снегом
number of days in a year with measurable snow, total from August to July|número de días con nieve medible de agosto a julio|число дней с измеримым снегом с августа по июль
number of days in a month with daily maximum temperature >= 35 degree C|número mensual de días con máxima diaria ≥ 35 °C|число дней в месяце с суточным максимумом ≥ 35 °C
number of days in a year with daily maximum temperature >= 35 degree C|número anual de días con máxima diaria ≥ 35 °C|число дней в году с суточным максимумом ≥ 35 °C
in relation to absolute daily total|en relación con el total diario absoluto|отношение к абсолютной суточной сумме
relation of the annual total to the possible maximum|relación entre total anual y máximo posible|отношение годовой суммы к возможному максимуму
relation of the monthly total to the possible maximum|relación entre total mensual y máximo posible|отношение месячной суммы к возможному максимуму
reduced value; total reduced to hydrological year (1.10. to 30.9.)|valor reducido; total referido al año hidrológico (1.10.–30.9.)|приведённое значение; сумма за гидрологический год (1.10–30.9)
""")
CH_PERIOD=_dictionary("""
daily|diaria|суточный
hourly|horaria|часовой
monthly|mensual|месячный
annual|anual|годовой
yearly|anual|годовой
ten minute|de diez minutos|10-минутный
ten minutes|de diez minutos|10-минутный
""")
CH_STAT=_dictionary("""
mean|media|среднее
maximum|máximo|максимум
minimum|mínimo|минимум
total|total|сумма
""")

def _ch_qual(s):
    if s in CH_QUAL:return CH_QUAL[s]
    if s.endswith(", homogeneous"):
        q=_ch_qual(s.removesuffix(", homogeneous"))
        if q:return (q[0]+" (homogéneo)",q[1]+" (однородный ряд)")
    for prefix,tr in (("homogeneous ",("serie homogénea","однородный ряд")),
                      ("absolute ",("absoluto","абсолютное значение"))):
        if s.startswith(prefix):
            q=_ch_qual(s[len(prefix):])
            if q:return _join(q,tr)
    # Differences and ratios retain the exact normal and statistic.
    m=re.fullmatch(r"(deviation|relation) of the homogeneous (.+?) (?:to|from) the norm 9120",s)
    if m:
        q=_ch_qual(m[2])
        if q:
            head=("Desviación respecto a la normal 1991–2020","Отклонение от нормы 1991–2020") if m[1]=="deviation" else ("Relación con la normal 1991–2020","Отношение к норме 1991–2020")
            return _join(head,_join(q,("serie homogénea","однородный ряд")))
    m=re.fullmatch(r"(.+) of the daily (maximum|maxima|minimum|minima)",s)
    if m:
        q=_ch_qual(m[1])
        if q:return _join(q,("de máximos diarios","суточных максимумов") if m[2] in ("maximum","maxima") else ("de mínimos diarios","суточных минимумов"))
    m=re.fullmatch(r"(.+) \(statistically derived\)",s)
    if m:
        q=_ch_qual(m[1])
        if q:return _join(q,("derivación estadística","статистически полученное значение"))
    m=re.fullmatch(r"(daily|hourly|monthly|annual|yearly|ten minutes?) (mean|maximum|minimum|total)(?: in (km/h|m/s))?",s)
    if m:
        p=CH_PERIOD[m[1]];t=CH_STAT[m[2]];unit=f" ({m[3]})" if m[3] else ""
        return (t[0]+" "+p[0]+unit,t[1]+" — "+p[1]+unit)
    m=re.fullmatch(r"maximum in (km/h|m/s)",s)
    if m:return ("máximo ("+m[1]+")","максимум ("+m[1]+")")
    return None

def swiss_names(english,german):
    english=" ".join(str(english).split())
    if not english or not german:return None
    esru=CH_DIRECT.get(english)
    if not esru:
        # A published source uses a colon rather than a semicolon here.
        s=english.replace("Sunshine duration: ","Sunshine duration; ")
        base,sep,qual=s.partition("; ")
        if base not in CH_BASE:return None
        esru=CH_BASE[base]
        if sep:
            q=_ch_qual(qual)
            if not q:return None
            esru=_join(esru,q)
    return (english,german,esru[0],esru[1])
