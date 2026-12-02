FROM python:3.12-slim
WORKDIR /app
# copy the requirements file in the workdir
COPY requirements.txt .
# install the Python requirements
RUN pip install --no-cache-dir -r requirements.txt

COPY services/calculItinéraire/ .
#fonctions pour le calcul d'itinéraire
COPY utils/ .

CMD ["python", "calculItinéaire.py"]
