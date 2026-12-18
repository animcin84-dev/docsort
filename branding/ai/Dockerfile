FROM clusterzx/paperless-ai:4.11.0

# DocSort classifier layer: strict document-type schema, no filename bias,
# smart head+middle+tail excerpt for long documents.
COPY apply_ai_patch.mjs /tmp/apply_ai_patch.mjs
RUN node /tmp/apply_ai_patch.mjs /app/dist && rm /tmp/apply_ai_patch.mjs
