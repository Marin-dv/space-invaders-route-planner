# Build with Maven image
FROM maven:3.10-eclipse-temurin-25-alpine AS build
WORKDIR /app
# Copy only the pom first so dependencies are cached between builds
COPY pom.xml .
RUN mvn -q dependency:go-offline
# Compile jar from Maven
COPY src ./src
RUN mvn -q clean package -DskipTests

# Then run the jar
FROM eclipse-temurin:25-alpine-3.24
WORKDIR /app
COPY --from=build /app/target/*.jar app.jar
EXPOSE 3201
ENTRYPOINT ["java", "-jar", "app.jar"]