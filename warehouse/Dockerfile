FROM postgres:16
# PostGIS from the PostgreSQL apt repository, with the server upgraded to the
# same 16.x release it was built against.
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-16 postgresql-16-postgis-3 \
 && rm -rf /var/lib/apt/lists/*
