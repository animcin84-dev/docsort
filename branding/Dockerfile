FROM ghcr.io/paperless-ngx/paperless-ngx:3.6.2

COPY apply_branding.py /tmp/apply_branding.py
COPY assets/ /tmp/docsort-assets/

RUN python3 /tmp/apply_branding.py /tmp/docsort-assets \
    && rm -rf /tmp/apply_branding.py /tmp/docsort-assets
