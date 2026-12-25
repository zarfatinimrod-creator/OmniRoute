# Run `python3 tools/vendor.py` (from income/apify-actors) before building: it copies
# the puzzlebooks modules, common/ and the fonts this image needs into src/.
FROM apify/actor-python:3.13

COPY --chown=myuser:myuser requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=myuser:myuser . ./

CMD ["python3", "-m", "src"]
