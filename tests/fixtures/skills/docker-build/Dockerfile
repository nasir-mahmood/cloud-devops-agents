FROM node:latest
ADD https://example.com/tool.tar.gz /tmp/
RUN apt-get update
RUN apt-get install -y curl
RUN curl -fsSL https://example.com/install.sh | sh
COPY . .
RUN npm install
EXPOSE 3000
CMD npm start
