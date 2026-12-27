"""Shared measured-variable table: native identities, independent optional QC.

Names are presentation only. The provider registry remains authoritative.
Unknown specialist descriptions are displayed verbatim, not guessed.
"""
from dataclasses import dataclass
import re
from .i18n import get_locale

LANGS=("en","de","es","ru")
TEXT={
"en":("Load","Measured variable","Code","Unit","Statistic","QC flag","Search variables","Page","Select all","Clear all","Select available flags","Clear flags","Selected variables","Selected QC groups","No separate QC field established","Provider-defined","No quality flags requested by default. Missing QC is not verified quality.","QC is contained in the archive; only selected groups are retained.","Original source description"),
"de":("Laden","Messgröße","Code","Einheit","Statistik","Qualitätsflag","Messgrößen suchen","Seite","Alle auswählen","Alle abwählen","Verfügbare Flags auswählen","Flags abwählen","Gewählte Messgrößen","Gewählte Qualitätsgruppen","Kein separates Qualitätsfeld belegt","Anbieterdefiniert","Standardmäßig keine Qualitätsflags. Fehlende Flags sind kein Qualitätsnachweis.","Flags sind im Archiv enthalten; nur gewählte Gruppen werden gespeichert.","Originalbeschreibung"),
"es":("Cargar","Variable medida","Código","Unidad","Estadística","Indicador de calidad","Buscar variables","Página","Seleccionar todas","Deseleccionar todas","Seleccionar indicadores disponibles","Quitar indicadores","Variables seleccionadas","Grupos de calidad seleccionados","Sin campo de calidad independiente verificado","Definida por el proveedor","Por defecto no se solicitan indicadores. Su ausencia no demuestra calidad.","Los indicadores están en el archivo; solo se conservan los grupos seleccionados.","Descripción original"),
"ru":("Загрузить","Измеряемая величина","Код","Ед. изм.","Статистика","Флаг качества","Поиск величин","Страница","Выбрать все","Снять выбор","Выбрать доступные флаги","Отключить флаги","Выбранные величины","Выбранные группы качества","Отдельное поле качества не подтверждено","По методике поставщика","По умолчанию флаги не запрашиваются. Отсутствие флага не подтверждает качество.","Флаги входят в архив; сохраняются только выбранные группы.","Исходное описание")}
# Canonical quantities do not establish physical measurement equivalence.
NAMES={}
for line in """dry_bulb_temperature_c|Air temperature at 2 m|Lufttemperatur in 2 m|Temperatura del aire a 2 m|Температура воздуха на высоте 2 м
dry_bulb_temperature_min_c|Minimum air temperature at 2 m|Minimale Lufttemperatur in 2 m|Temperatura mínima del aire a 2 m|Минимальная температура воздуха на высоте 2 м
dry_bulb_temperature_max_c|Maximum air temperature at 2 m|Maximale Lufttemperatur in 2 m|Temperatura máxima del aire a 2 m|Максимальная температура воздуха на высоте 2 м
mean_daily_temperature_max_c|Mean of daily temperature maxima|Mittel der täglichen Temperaturmaxima|Media de máximas diarias|Среднее суточных максимумов температуры
mean_daily_temperature_min_c|Mean of daily temperature minima|Mittel der täglichen Temperaturminima|Media de mínimas diarias|Среднее суточных минимумов температуры
air_temperature_0_05m_c|Air temperature at 5 cm|Lufttemperatur in 5 cm|Temperatura del aire a 5 cm|Температура воздуха на высоте 5 см
air_temperature_0_05m_min_c|Minimum air temperature at 5 cm|Minimale Lufttemperatur in 5 cm|Temperatura mínima del aire a 5 cm|Минимальная температура воздуха на высоте 5 см
air_temperature_0_05m_max_c|Maximum air temperature at 5 cm|Maximale Lufttemperatur in 5 cm|Temperatura máxima del aire a 5 cm|Максимальная температура воздуха на высоте 5 см
relative_humidity_pct|Relative humidity|Relative Luftfeuchte|Humedad relativa|Относительная влажность воздуха
atmospheric_station_pressure_pa|Station air pressure|Stationsluftdruck|Presión atmosférica de estación|Атмосферное давление на станции
sea_level_pressure_qff_pa|Sea-level pressure (QFF)|Luftdruck auf Meereshöhe (QFF)|Presión al nivel del mar (QFF)|Давление на уровне моря (QFF)
sea_level_pressure_qnh_pa|Sea-level pressure (QNH)|Luftdruck auf Meereshöhe (QNH)|Presión al nivel del mar (QNH)|Давление на уровне моря (QNH)
vapour_pressure_pa|Water vapour pressure|Wasserdampfdruck|Presión de vapor de agua|Парциальное давление водяного пара
dew_point_temperature_c|Dew-point temperature|Taupunkttemperatur|Temperatura de rocío|Температура точки росы
dwd_calculated_dew_point_temperature_c|Calculated dew point (DWD)|Berechnete Taupunkttemperatur (DWD)|Punto de rocío calculado (DWD)|Расчётная точка росы (DWD)
wind_speed_min_m_s|Minimum wind speed|Minimale Windgeschwindigkeit|Velocidad mínima del viento|Минимальная скорость ветра
wind_speed_max_minute_mean_of_3s_maxima_m_s|Maximum of 1-minute means of 3-second wind maxima|Maximum der Minutenmittel der 3-Sekunden-Maxima|Máximo de medias de un minuto de máximos de 3 segundos|Максимум минутных средних трёхсекундных максимумов ветра
dwd_precipitation_indicator|Precipitation report code (DWD)|Niederschlagsindikator (DWD)|Código de precipitación (DWD)|Исходный индикатор осадков (DWD)
wet_bulb_temperature_c|Wet-bulb temperature|Feuchtkugeltemperatur|Temperatura de bulbo húmedo|Температура влажного термометра
wind_speed_m_s|Wind speed|Windgeschwindigkeit|Velocidad del viento|Скорость ветра
wind_vector_mean_speed_m_s|Vector-mean wind speed at 10 m|Vektoriell gemittelte Windgeschwindigkeit in 10 m|Velocidad vectorial media del viento a 10 m|Векторная средняя скорость ветра на высоте 10 м
sea_level_pressure_provider_reduced_pa|Reduced air pressure (provider method)|Reduzierter Luftdruck (Anbietermethode)|Presión reducida (método del proveedor)|Приведённое давление (методика поставщика)
air_temperature_0_05m_provider_reference_c|Air temperature at 5 cm (published tsmin)|Lufttemperatur in 5 cm (Originalwert tsmin)|Temperatura del aire a 5 cm (valor tsmin)|Температура воздуха на высоте 5 см (исходный tsmin)
wind_direction_deg|Wind direction|Windrichtung|Dirección del viento|Направление ветра
wind_gust_speed_m_s|Peak wind gust|Spitzenböe|Ráfaga máxima|Максимальный порыв ветра
wind_gust_direction_deg|Direction of peak gust|Richtung der Spitzenböe|Dirección de ráfaga máxima|Направление максимального порыва
wind_force_beaufort|Wind force (Beaufort)|Windstärke (Beaufort)|Fuerza del viento (Beaufort)|Сила ветра по Бофорту
global_horizontal_radiation_wh_m2|Global horizontal solar radiation|Horizontale Globalstrahlung|Radiación solar global horizontal|Суммарная горизонтальная солнечная радиация
diffuse_horizontal_radiation_wh_m2|Diffuse horizontal solar radiation|Horizontale Diffusstrahlung|Radiación solar difusa horizontal|Рассеянная горизонтальная солнечная радиация
direct_normal_radiation_wh_m2|Direct normal solar radiation|Direktnormalstrahlung|Radiación solar directa normal|Прямая нормальная солнечная радиация
horizontal_infrared_radiation_intensity_wh_m2|Incoming longwave radiation|Einfallende langwellige Strahlung|Radiación de onda larga entrante|Приходящая длинноволновая радиация
sunshine_duration_s|Sunshine duration|Sonnenscheindauer|Duración de insolación|Продолжительность солнечного сияния
total_sky_cover_tenths|Total cloud cover|Gesamtbewölkung|Nubosidad total|Общая облачность
total_precipitation_depth_mm|Total precipitation depth|Niederschlagshöhe|Precipitación total|Суммарное количество осадков
total_precipitation_mm|Total precipitation depth|Niederschlagshöhe|Precipitación total|Суммарное количество осадков
liquid_precipitation_depth_mm|Precipitation depth (provider convention)|Niederschlagshöhe (Anbieterkonvention)|Precipitación (convención del proveedor)|Количество осадков (методика поставщика)
calendar_day_precipitation_mm|Calendar-day precipitation|Kalendertäglicher Niederschlag|Precipitación del día civil|Осадки за календарные сутки
maximum_daily_precipitation_mm|Maximum daily precipitation|Maximaler Tagesniederschlag|Precipitación diaria máxima|Максимальное суточное количество осадков
precipitation_duration_min|Precipitation duration|Niederschlagsdauer|Duración de precipitación|Продолжительность осадков
precipitation_form|Precipitation form|Niederschlagsform|Forma de precipitación|Вид осадков
dwd_daily_kl_precipitation_form|Precipitation form|Niederschlagsform|Forma de precipitación|Вид осадков
snow_depth_cm|Snow depth|Schneehöhe|Espesor de nieve|Высота снежного покрова
automatic_snow_depth_cm|Automatic snow depth|Automatisch gemessene Schneehöhe|Espesor de nieve automático|Высота снега (автоматическое измерение)
manual_snow_depth_cm|Manual snow depth|Manuell gemessene Schneehöhe|Espesor de nieve manual|Высота снега (ручное измерение)
fao_reference_evaporation_mm|FAO reference evaporation|FAO-Referenzverdunstung|Evaporación de referencia FAO|Эталонное испарение FAO""".splitlines():
    k,*v=line.split("|");NAMES[k]=tuple(v)

STATS={}
for line in """mean|Mean|Mittelwert|Media|Среднее
min|Minimum|Minimum|Mínimo|Минимум
max|Maximum|Maximum|Máximo|Максимум
sum|Sum|Summe|Suma|Сумма
sample|Instantaneous / sampled|Momentan-/Terminwert|Instantáneo / muestra|Мгновенное / срочное значение
duration|Duration|Dauer|Duración|Продолжительность
category|Category code / label|Kategoriecode / Bezeichnung|Código / etiqueta categórica|Код / название категории
direction|Direction|Richtung|Dirección|Направление
paired_max_direction|Direction at maximum|Richtung beim Maximum|Dirección en el máximo|Направление при максимуме
energy_from_mean|Mean irradiance|Mittlere Bestrahlungsstärke|Irradiancia media|Средняя облучённость
midrange_extrema|Mean of extrema|Mittel aus Extremwerten|Media de extremos|Полусумма экстремумов
scheduled_sample_mean|Mean of scheduled observations|Mittel der Terminwerte|Media de observaciones a horas fijas|Среднее срочных наблюдений
mean_of_daily_means|Mean of daily means|Mittel der Tagesmittel|Media de medias diarias|Среднее суточных средних
mean_of_daily_extrema|Mean of daily extrema|Mittel der Tagesextrema|Media de extremos diarios|Среднее суточных экстремумов
provider_mean|Provider-defined mean|Anbieterspezifischer Mittelwert|Media según el proveedor|Среднее по методике поставщика
provider_reference_value|Provider reference value|Anbieterbezugswert|Valor de referencia del proveedor|Опорное значение поставщика
event_count|Number of days/events|Anzahl Tage/Ereignisse|Número de días/eventos|Количество дней/событий
longest_run|Longest sequence|Längste Folge|Secuencia más larga|Наибольшая непрерывная последовательность
provider_degree_index|Published degree index|Veröffentlichter Gradindex|Índice de grados publicado|Исходный градусный индекс
provider_index_duration|Published index duration|Veröffentlichte Indexdauer|Duración del índice publicado|Исходная продолжительность индекса
relative_to_norm|Relative to reference normal|Verhältnis zur Klimanorm|Relativo a la normal climática|Отношение к климатической норме
deviation_from_norm|Deviation from reference normal|Abweichung von der Klimanorm|Desviación de la normal climática|Отклонение от климатической нормы
relative_sunshine|Relative sunshine duration|Relative Sonnenscheindauer|Duración relativa de insolación|Относительная продолжительность сияния
published_evaporation|Published evaporation|Veröffentlichte Verdunstung|Evaporación publicada|Исходное испарение
total|Published total|Veröffentlichte Summe|Total publicado|Исходная сумма
maximum|Maximum|Maximum|Máximo|Максимум
minimum|Minimum|Minimum|Mínimo|Минимум
snapshot|Snapshot|Momentanwert|Valor instantáneo|Мгновенное значение
categorical|Category code / label|Kategoriecode / Bezeichnung|Código / etiqueta categórica|Код / название категории
provider_defined|Provider-defined|Anbieterdefiniert|Definida por el proveedor|По методике поставщика""".splitlines():
    k,*v=line.split("|");STATS[k]=tuple(v)

@dataclass(frozen=True)
class Row:
    code:str
    unit:str
    quantity:str
    statistic:str
    description:str
    quality:str=""
    quality_label:str=""
    description_de:str=""
    sort_description:str=""
    provider:str=""
    collection:str=""

_HOURLY_TRANSLATIONS={
"sea_level_pressure_dwd_pa":["Luftdruck auf Meereshöhe (DWD P)","Presión a nivel del mar (DWD P)","Давление на уровне моря (DWD P)"],
"dwd_hourly_precipitation_indicator":["Niederschlagsindikator (RS_IND)","Indicador de precipitación (RS_IND)","Индикатор осадков (RS_IND)"],
"dwd_hourly_precipitation_form":["Niederschlagsform (WRTR)","Forma de precipitación (WRTR)","Форма осадков (WRTR)"],
"dwd_solar_sunshine_duration_s":["Sonnenscheindauer (ST)","Duración de insolación (ST)","Продолжительность солнечного сияния (ST)"],
"dwd_solar_zenith_deg":["Sonnenzenitwinkel","Ángulo cenital solar","Зенитный угол Солнца"],
"dry_bulb_temperature_dwd_td_c":["Lufttemperatur (TD)","Temperatura del aire (TD)","Температура воздуха (TD)"],
"absolute_humidity_dwd_calculated_g_m3":["Berechnete absolute Feuchte (TF)","Humedad absoluta calculada (TF)","Расчётная абсолютная влажность (TF)"],
"vapour_pressure_dwd_calculated_pa":["Berechneter Dampfdruck (TF)","Presión de vapor calculada (TF)","Расчётное давление пара (TF)"],
"wet_bulb_temperature_dwd_calculated_c":["Berechnete Feuchtkugeltemperatur (TF)","Temperatura de bulbo húmedo calculada (TF)","Расчётная температура влажного термометра (TF)"],
"dwd_moisture_barometric_pressure_pa":["Barometerdruck (TF)","Presión barométrica (TF)","Барометрическое давление (TF)"],
"dry_bulb_temperature_dwd_tf_c":["Lufttemperatur (TF)","Temperatura del aire (TF)","Температура воздуха (TF)"],
"relative_humidity_dwd_tf_pct":["Relative Feuchte (TF)","Humedad relativa (TF)","Относительная влажность (TF)"],
"dew_point_temperature_dwd_tf_c":["Taupunkt (TF)","Punto de rocío (TF)","Точка росы (TF)"],
"dwd_visibility_m":["Sichtweite","Visibilidad","Дальность видимости"],
"dwd_visibility_observation_method":["Sichtweiten-Messmethode","Método de medición de visibilidad","Метод определения видимости"],
"dwd_weather_phenomenon_code":["Wettercode (WW)","Código de tiempo (WW)","Код погодного явления (WW)"],
"dwd_weather_phenomenon_text":["Originale Wetterbeschreibung","Descripción original del tiempo","Исходное описание погоды"],
"wind_speed_dwd_synop_m_s":["Synoptische Windgeschwindigkeit","Velocidad del viento sinóptico","Синоптическая скорость ветра"],
"wind_direction_dwd_synop_deg":["Synoptische Windrichtung","Dirección del viento sinóptico","Синоптическое направление ветра"],
"dwd_cloudiness_total_sky_cover_tenths":["Gesamtbedeckung (cloudiness)","Nubosidad total (cloudiness)","Общая облачность (cloudiness)"],
"dwd_cloudiness_cloud_observation_method":["Wolkenmessmethode (cloudiness)","Método de observación (cloudiness)","Метод наблюдения облаков (cloudiness)"],
"dwd_cloud_type_total_sky_cover_tenths":["Gesamtbedeckung (cloud_type)","Nubosidad total (cloud_type)","Общая облачность (cloud_type)"],
"dwd_cloud_type_cloud_observation_method":["Wolkenmessmethode (cloud_type)","Método de observación (cloud_type)","Метод наблюдения облаков (cloud_type)"],
"dwd_cloud_layer_1_cover_tenths":["Schicht 1: Bedeckung","Capa 1: Cobertura","Слой 1: Облачность"],
"dwd_cloud_layer_1_base_height_m":["Schicht 1: Untergrenze","Capa 1: Altura de base","Слой 1: Высота нижней границы"],
"dwd_cloud_layer_1_type_code":["Schicht 1: Wolkenart (Code)","Capa 1: Tipo de nube (código)","Слой 1: Тип облаков (код)"],
"dwd_cloud_layer_1_type_abbreviation":["Schicht 1: Wolkenart (Kürzel)","Capa 1: Abreviatura","Слой 1: Тип облаков (сокращение)"],
"dwd_cloud_layer_2_cover_tenths":["Schicht 2: Bedeckung","Capa 2: Cobertura","Слой 2: Облачность"],
"dwd_cloud_layer_2_base_height_m":["Schicht 2: Untergrenze","Capa 2: Altura de base","Слой 2: Высота нижней границы"],
"dwd_cloud_layer_2_type_code":["Schicht 2: Wolkenart (Code)","Capa 2: Tipo de nube (código)","Слой 2: Тип облаков (код)"],
"dwd_cloud_layer_2_type_abbreviation":["Schicht 2: Wolkenart (Kürzel)","Capa 2: Abreviatura","Слой 2: Тип облаков (сокращение)"],
"dwd_cloud_layer_3_cover_tenths":["Schicht 3: Bedeckung","Capa 3: Cobertura","Слой 3: Облачность"],
"dwd_cloud_layer_3_base_height_m":["Schicht 3: Untergrenze","Capa 3: Altura de base","Слой 3: Высота нижней границы"],
"dwd_cloud_layer_3_type_code":["Schicht 3: Wolkenart (Code)","Capa 3: Tipo de nube (código)","Слой 3: Тип облаков (код)"],
"dwd_cloud_layer_3_type_abbreviation":["Schicht 3: Wolkenart (Kürzel)","Capa 3: Abreviatura","Слой 3: Тип облаков (сокращение)"],
"dwd_cloud_layer_4_cover_tenths":["Schicht 4: Bedeckung","Capa 4: Cobertura","Слой 4: Облачность"],
"dwd_cloud_layer_4_base_height_m":["Schicht 4: Untergrenze","Capa 4: Altura de base","Слой 4: Высота нижней границы"],
"dwd_cloud_layer_4_type_code":["Schicht 4: Wolkenart (Code)","Capa 4: Tipo de nube (código)","Слой 4: Тип облаков (код)"],
"dwd_cloud_layer_4_type_abbreviation":["Schicht 4: Wolkenart (Kürzel)","Capa 4: Abreviatura","Слой 4: Тип облаков (сокращение)"]
}
def localized_names(row):
    """Return a complete four-language label tuple, or None for audit."""
    q=row.quantity
    from .measured_native_names import at_names,swiss_names
    # Source-native identities retain their source-specific qualifiers.
    if row.provider=="geosphere" and (not q or q.startswith("geosphere_native_") or q=="geosphere_gust_time_native"):
        names=at_names(row.description)
        if names:return names
    if row.provider=="meteoswiss" and (not q or q.startswith("meteoswiss:")):
        names=swiss_names(row.description,row.description_de)
        if names:return names
    if q in NAMES:return NAMES[q]
    from .dwd_daily import BY_QUANTITY
    if q in BY_QUANTITY:return BY_QUANTITY[q].names
    from .dwd_calendar_products import BY_QUANTITY as CALENDAR_QUANTITIES
    if q in CALENDAR_QUANTITIES:return CALENDAR_QUANTITIES[q].names
    if q in _HOURLY_TRANSLATIONS:
        from .dwd_hourly_registry import BY_QUANTITY
        return (BY_QUANTITY[q].label,*_HOURLY_TRANSLATIONS[q])
    match=re.fullmatch(r"ground_temperature_(\d+)_(\d+)m_c",q)
    if match:
        depth=float(match[1]+"."+match[2])
        return (f"Ground temperature at {depth:g} m",f"Bodentemperatur in {depth:g} m",
                f"Temperatura del suelo a {depth:g} m",f"Температура грунта на глубине {depth:g} м")
    if row.provider=="geosphere":return at_names(row.description)
    if row.provider=="meteoswiss":return swiss_names(row.description,row.description_de)
    return None

def name(row,locale):
    i=LANGS.index(locale) if locale in LANGS else 0
    labels=localized_names(row)
    if labels:return labels[i]
    return (row.description_de if locale=="de" and row.description_de else row.description) or row.quantity or row.code

def field_row(dataset,field):
    """One presentation authority for loaded fields and the selection table."""
    a=dataset.data.attrs
    source=field.native_title or field.display_name or field.evidence or field.quantity
    binding=a.get("r235_provider_binding",{})
    if str(dataset.climate_id).startswith("geosphere:"):
        meta=a.get("geosphere_parameter_metadata",{})
        raw=meta.get(field.code,{})
        if not raw:
            raw=next((m for m in a.get("native_parameter_metadata",{}).values() if m.get("native_id")==field.code),{})
        source=raw.get("long_name") or source
        return Row(field.code,field.unit,field.quantity,field.statistic,source,
                   description_de=source,provider="geosphere",collection=binding.get("collection",""))
    if str(dataset.climate_id).startswith("meteoswiss:") or a.get("source_parameter_audit"):
        audit=a.get("source_parameter_audit",{}).get(field.code,{})
        md=audit.get("metadata",{})
        source=audit.get("description") or source
        de=next((str(md[k]) for k in ("parameter_description_de","parameter_name_de","parameter_longname_de","description_de") if md.get(k)),"")
        return Row(field.code,field.unit,field.quantity,field.statistic,source,
                   description_de=de,provider="meteoswiss",collection=a.get("network",""))
    return Row(field.code,field.unit,field.quantity,field.statistic,source,provider="dwd" if str(dataset.climate_id).startswith("dwd:") else "")

def field_name(dataset,field,locale):
    return name(field_row(dataset,field),locale)

def stat(row,locale):
    i=LANGS.index(locale) if locale in LANGS else 0
    return STATS.get(row.statistic,STATS["provider_defined"])[i]

def at_rows(key,variables,params):
    from . import measured_science as science
    out=[]
    for code,v in variables.items():
        p=params[code];q=v.canonical_id or "";s=v.statistic.value
        known=science.AT_CAL.get((key.resolution.value,code))
        # Match the actual official description/unit before using a registry
        # statistical interpretation. Unmapped native fields stay source-defined.
        if known and p.unit==known[1] and science._text(p.description or p.long_name)==science._text(known[3]):
            q,s=known[0],known[2]
        elif known and p.unit==known[1] and science._text(p.long_name)==science._text(known[3]):
            q,s=known[0],known[2]
        flag=code+"_flag"
        quality=flag if flag in params and params[flag].unit.strip().lower()=="code" else ""
        desc=p.long_name or p.description or code
        from .geosphere_extra_fields import EXTRA
        e=EXTRA.get(key.collection,{}).get(code)
        if e is not None:
            q="" if e.native_only else e.output
            s={"sample":"sample","vector_mean":"mean"}.get(e.statistic,e.statistic)
        out.append(Row(code,p.unit,q,s,desc,quality,quality,desc,
                       " ".join(dict.fromkeys((desc,getattr(p,"description","") or ""))),
                       provider="geosphere",collection=key.collection))
    return tuple(out)

def dwd_rows(key,variables):
    from .dwd_provider import FIXED
    from .dwd_calendar import FIELDS
    from .measured_science import DWD_CAL
    out=[]
    for code,v in variables.items():
        if key.resolution in FIXED:
            product,field=code.split(":",1)
            q=v.canonical_id or "";s=v.statistic.value
            if q in ("total_precipitation_depth_mm","sunshine_duration_s","precipitation_duration_min") or q.endswith("_wh_m2"):s="sum"
            elif q=="wind_gust_speed_m_s":s="max"
            elif q=="wind_direction_deg":s="direction"
            from .dwd_hourly_registry import F as HOURLY_EXTRA
            from .dwd_10min_registry import FIELDS as EXTRA_10MIN
            extra=HOURLY_EXTRA.get((product,field)) if FIXED[key.resolution]==60 else None
            ten=EXTRA_10MIN.get(field) if FIXED[key.resolution]==10 else None
            if extra:s=extra.statistic
            if ten:s=ten.statistic
            out.append(Row(code,v.native_unit,q,s,extra.label if extra else ten.description if ten else q or code,product,"QN* · "+product))
        elif key.resolution.value=="daily" and ":" in code:
            from .dwd_daily import spec,product_for,field_qgroup
            f=spec(code);qc=field_qgroup(product_for(code),f)
            out.append(Row(code,f.unit,f.quantity,f.statistic,f.names[0],qc,qc,f.names[1]))
        elif key.resolution.value in ("monthly","annual") and ":" in code:
            from .dwd_calendar_products import spec,product_for,qgroup
            f=spec(key.resolution.value,code);qc=qgroup(product_for(code),f.quality_group)
            out.append(Row(code,f.unit,f.quantity,f.statistic,f.names[0],qc,qc,f.names[1]))
        else:
            f=FIELDS[key.resolution.value][code]
            q=DWD_CAL[key.resolution.value].get(code,"precipitation_form" if code=="RSKF" else "")
            s="category" if code=="RSKF" else "mean_of_daily_extrema" if q.startswith("mean_daily_temperature_") else f.statistic
            out.append(Row(code,f.unit,q,s,f.description,f.quality_group or "",f.quality_group or ""))
    return tuple(out)

def swiss_rows(network,variables):
    from .meteoswiss_registry import REGISTRY
    from .meteoswiss_network_science import NETWORK_PARAMETERS
    from .meteoswiss_native_statistics import native_spec
    out=[]
    for code,a in variables.items():
        spec=native_spec(network,code) if a["status"]=="native_matched" else (
             REGISTRY.get(code) if network=="smn" else getattr(NETWORK_PARAMETERS[network].get(code),"spec",None))
        q=getattr(spec,"quantity","");s=getattr(spec,"statistic","provider_defined")
        md=a.get("metadata",{})
        de=next((str(md[k]) for k in ("parameter_description_de","parameter_name_de","parameter_longname_de","description_de") if md.get(k)),"")
        out.append(Row(code,a["unit"],q,s,a["description"],description_de=de,
                       provider="meteoswiss",collection=network))
    return tuple(out)

def admitted(rows,selected,flags):
    codes=set(selected);requested=set(flags)
    return (tuple(r.code for r in rows if r.code in codes),
            tuple(dict.fromkeys(r.quality for r in rows if r.code in codes and r.quality and r.quality in requested)))

def dwd_retained_columns(data,key,groups):
    """Report quality is not a variable-level QC verdict; retain chosen groups."""
    from .dwd_provider import FIXED
    groups=set(groups)
    if key.resolution in FIXED:
        quality=[c for c in data.columns if str(c).startswith("quality_flag__dwd_")]
        keep=[c for c in quality if any(str(c).startswith("quality_flag__dwd_"+g+"_") for g in groups)]
    else:
        quality=[c for c in data.columns if re.fullmatch(r"(?:[a-z_]+:)?QN(?:_[0-9]+)?",str(c))]
        keep=[c for c in quality if c in groups or (":" in c and c.split(":",1)[0]+":QN*" in groups)]
    return tuple(quality),tuple(keep)

def _toggle(state,key,item,view):
    selected=list(state.get(key,()))
    if state[view] and item not in selected:selected.append(item)
    elif not state[view] and item in selected:selected.remove(item)
    state[key]=selected

def _set(state,key,values):state[key]=list(values)

def _checkbox(area,state,key,item,view,*,disabled=False,help=None):
    value=item in state.get(key,())
    if state.get(view)!=value:state[view]=value
    area.checkbox(" ",key=view,disabled=disabled,label_visibility="collapsed",
                  help=help,on_change=_toggle,args=(state,key,item,view))

# Local table viewport. Do not override ordinary responsive forms.
TABLE_STYLE = """
<style>
[class*="st-key-"][class*="_r237_responsive_grid"] {
    width: 100%; max-width: 100%; min-width: 0;
    overflow-x: auto !important; overscroll-behavior-x: contain;
}
[class*="st-key-"][class*="_r237_responsive_grid"] [data-testid="stHorizontalBlock"] {
    display: grid !important;
    grid-template-columns: minmax(0,.55fr) minmax(0,5.1fr) minmax(0,2fr)
                           minmax(0,.55fr) minmax(0,1.55fr) minmax(0,.85fr);
    gap: .55rem; width: 100%; min-width: 820px; align-items: center;
}
[class*="st-key-"][class*="_r237_responsive_grid"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    width: auto !important; min-width: 0 !important; max-width: none !important;
    overflow-wrap: anywhere;
}
[class*="st-key-"][class*="_r237_responsive_grid"] [data-testid="stMarkdownContainer"] {
    overflow-wrap: anywhere;
}
[class*="st-key-"][class*="_r237_responsive_grid"] [data-testid="stMarkdownContainer"] p {
    font-size: .9rem; line-height: 1.35; margin-bottom: 0;
}
[class*="st-key-"][class*="_r237_responsive_grid"] [data-testid="stVerticalBlock"] {
    gap: .35rem;
}
</style>
"""

PAGE_SIZE=20
DETAILS={"en":"Technical details","de":"Technische Details","es":"Detalles técnicos","ru":"Технические сведения"}

def parameter_help(row,availability,locale):
    from .measured_parameter_order import availability_label
    lines=[row.description] if row.description else []
    if availability is not None:lines.append(availability_label(availability,locale))
    return "\n\n".join(lines) or None

def render_request_table(st,rows,prefix,first,last,*,archive_quality=False,availability=None,source_details=()):
    """Draft-only reruns: no catalogue, map, provider or download execution.

    The canonical selection is written into session state on every local
    interaction. The external download button triggers a full rerun and
    revalidates the draft against the current provider/date scope.
    """
    from .measured_session import request_receipt
    @st.fragment
    def draft():
        selected,flags=render(st,rows,prefix,archive_quality=archive_quality,
                              availability=availability,source_details=source_details)
        request_receipt(st,prefix,first,last,selected)
        return selected,flags
    return draft()

def render(st,rows,prefix,*,archive_quality=False,availability=None,source_details=()):
    """Paginated native checkbox table. Canonical request keys survive locales."""
    import json,os
    state=st.session_state;locale=get_locale(state);l=TEXT.get(locale,TEXT["en"])
    from .measured_parameter_order import ordered,TEXT as AVAIL_TEXT
    rows=ordered(rows)
    key=prefix+"_variables";qkey=prefix+"_quality_flags"
    outside={r.code for r in rows if availability is not None and r.code in availability and availability[r.code].status=="outside"}
    eligible=tuple(r for r in rows if r.code not in outside)
    # Preserve draft flags independently; effective requests always intersect
    # selected physical fields and admitted groups. No orphan QC requests.
    selected,flags=admitted(eligible,state.get(key,()),state.get(qkey,()))
    state[key]=list(selected)
    valid_groups={r.quality for r in rows if r.quality}
    state[qkey]=[q for q in state.get(qkey,()) if q in valid_groups]
    with st.container(key=key+"__i18n_"+locale):
        al=AVAIL_TEXT.get(locale,AVAIL_TEXT["en"])
        hide=True
        if outside:
            hide=st.checkbox(al[0],value=True,key=prefix+"_hide_outside")
        search_col,all_col,clear_col=st.columns([4,1,1],vertical_alignment="bottom")
        search=search_col.text_input(l[6],key=prefix+"_var_search",placeholder=l[6],label_visibility="collapsed").strip().casefold()
        all_col.button(l[8],key=prefix+"_all_vars",on_click=_set,args=(state,key,[r.code for r in eligible]))
        clear_col.button(l[9],key=prefix+"_clear_vars",on_click=_set,args=(state,key,[]))
        matches=[r for r in rows if (not hide or r.code not in outside) and (not search or search in " ".join((r.code,r.unit,name(r,locale),r.description,stat(r,locale))).casefold())]
        matches.sort(key=lambda r:(0 if search and r.code.casefold()==search else 1,))
        pages=max(1,(len(matches)+PAGE_SIZE-1)//PAGE_SIZE)
        pgkey=prefix+"_var_page"
        if not 1<=state.get(pgkey,1)<=pages:state[pgkey]=1
        page=int(state.get(pgkey,1)) if pages>1 else 1
        st.html(TABLE_STYLE)
        with st.container(key=prefix+"_r237_responsive_grid"):
            widths=[.55,5.1,2.0,.55,1.55,.85]
            for i,(area,heading) in enumerate(zip(st.columns(widths),l[:6])):
                area.markdown("**"+heading+"**",help=l[16] if i==5 else al[1] if i==1 and availability is not None else None)
            for r in matches[(page-1)*PAGE_SIZE:page*PAGE_SIZE]:
                with st.container(key=prefix+"_row_"+r.code.encode().hex()):
                    a,b,c,d,e,f=st.columns(widths,vertical_alignment="center")
                    token=r.code.encode().hex()
                    status=availability.get(r.code) if availability is not None else None
                    _checkbox(a,state,key,r.code,prefix+"_v_"+token,disabled=r.code in outside,
                              help=parameter_help(r,status,locale))
                    b.write(name(r,locale))
                    if status is not None and status.status in ("partial","outside"):
                        b.caption(al[5] if status.status=="partial" else al[6])
                    c.write(r.code)
                    d.write(r.unit)
                    e.write(stat(r,locale))
                    if r.quality:
                        # Keep the optional group identity in help, not a
                        # second line that doubles every flagged row's height.
                        _checkbox(f,state,qkey,r.quality,prefix+"_q_"+token,
                                  disabled=r.code not in selected,help=r.quality_label or r.quality)
                    else:f.caption("—",help=l[14])
        if pages>1:
            st.number_input(l[7],min_value=1,max_value=pages,step=1,key=pgkey)
        with st.expander(DETAILS.get(locale,DETAILS["en"]),expanded=False):
            for detail in source_details:st.caption(detail)
            st.caption(l[16])
            if archive_quality:st.caption(l[17])
            if availability is not None:st.caption(al[1])
            if any(r.code in selected and r.quality for r in rows) or state[qkey]:
                with st.container(horizontal=True,gap="small"):
                    if any(r.code in selected and r.quality for r in rows):
                        st.button(l[10],key=prefix+"_all_qc",on_click=_set,args=(state,qkey,[r.quality for r in rows if r.code in selected and r.quality]))
                    if state[qkey]:
                        st.button(l[11],key=prefix+"_clear_qc",on_click=_set,args=(state,qkey,[]))
        selected,flags=admitted(eligible,state[key],state[qkey])
        st.caption(f"{l[12]}: {len(selected)} / {len(rows)} · {l[13]}: {len(flags)}")
        if any(os.environ.get(k) for k in ("IGE_R235HF1_BROWSER","IGE_R235_BROWSER_COUNTRY","IGE_R235A_BROWSER","IGE_R235C_BROWSER","IGE_R233C3_BROWSER","IGE_R235Q_CLOUD_BROWSER")):
            with st.container(key=prefix+"_table_receipt"):
                st.caption(json.dumps(dict(selected=list(selected),flags=list(flags),
                    full_runs=state.get("_r244f_full_runs"),
                    eligible=[r.code for r in eligible],visible=[r.code for r in matches],
                    rows=[dict(code=r.code,name=name(r,locale),unit=r.unit,statistic=stat(r,locale),quality=r.quality,
                               availability=availability[r.code].status if availability is not None and r.code in availability else None) for r in rows]),ensure_ascii=False,sort_keys=True))
    return selected,flags
