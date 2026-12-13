select
    report,
    page::int as page,
    image_no::int as image_no,
    variant,
    text,
    -- Numbers as they would be typed into a seed: thousands separators dropped, a trailing % removed.
    regexp_replace(regexp_replace(text, '(\d),(\d{3})', '\1\2', 'g'), '(\d)\s*%', '\1', 'g') as text_normalised,
    confidence::numeric as confidence,
    x::numeric as x,
    y::numeric as y,
    w::numeric as w,
    h::numeric as h
from {{ source('raw', 'ca_figure_ocr') }}
