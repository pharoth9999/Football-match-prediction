# Spark with Python, plus the driver Spark needs to talk to PostgreSQL.
FROM spark:4.2.1-python3
USER root
ADD --chmod=644 https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.15/postgresql-42.7.15.jar /opt/spark/jars/
USER spark
WORKDIR /app
