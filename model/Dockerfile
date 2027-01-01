# Python with scikit-learn, for the prediction model.
FROM python:3.14-slim
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.txt
# Show each printed line at once, and do not write cache files.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER nobody
WORKDIR /app
ENTRYPOINT ["python"]
