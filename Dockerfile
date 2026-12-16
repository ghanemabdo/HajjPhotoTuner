FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY hajj_photo_tuner.py test_tuner.py ./

# Photos are read from and written to /app/images: mount your local images folder there.
CMD ["python", "hajj_photo_tuner.py"]
