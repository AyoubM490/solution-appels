FROM node:20-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
# Pré-compiler le bundle JsSIP (évite le build au démarrage du conteneur)
RUN node_modules/.bin/esbuild node_modules/jssip/lib/JsSIP.js \
    --bundle --platform=browser --format=iife \
    --global-name=JsSIP --outfile=public/jssip.browser.js
EXPOSE 3000
CMD ["node", "server.js"]
