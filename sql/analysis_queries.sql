-- 1. Browse the integrated fact table.
SELECT city, state, report_date, confirmed_cases, deaths, recoveries,
       population, avg_temp_c, humidity_pct, precipitation_mm
FROM daily_city_metrics
ORDER BY report_date, city;

-- 2. Highest confirmed-case count in the sample dataset.
SELECT city, report_date, confirmed_cases
FROM daily_city_metrics
ORDER BY confirmed_cases DESC
LIMIT 5;

-- 3. Rows whose city population was not available in the lookup workbook.
SELECT city, state, population
FROM daily_city_metrics
WHERE population IS NULL;

-- 4. Average weather measurements by city.
SELECT city,
       ROUND(AVG(avg_temp_c), 2) AS mean_temp_c,
       ROUND(AVG(humidity_pct), 2) AS mean_humidity_pct,
       ROUND(AVG(precipitation_mm), 2) AS mean_precipitation_mm
FROM daily_city_metrics
GROUP BY city
ORDER BY city;
