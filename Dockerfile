FROM nginx:alpine
COPY default.conf /etc/nginx/conf.d/default.conf
COPY . /usr/share/nginx/html/
EXPOSE 7860
CMD ["nginx", "-g", "daemon off;"]

# Runtime identity: GET /api/build-info (szl.build-info/v1), observed from SZL_GIT_SHA.
ENV SZL_SERVICE_NAME=szl-energy-ledger
COPY 40-szl-build-info.sh /docker-entrypoint.d/40-szl-build-info.sh
RUN chmod 0755 /docker-entrypoint.d/40-szl-build-info.sh
