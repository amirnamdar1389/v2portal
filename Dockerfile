# DigitalXSh — production image (multi-stage, non-root, tiny)
FROM node:20-alpine AS base
RUN apk add --no-cache tini
WORKDIR /app

FROM base AS deps
# no production dependencies — nothing to install. Layer kept for clarity.
COPY package.json ./

FROM base AS runtime
ENV NODE_ENV=production \
    PORT=3000 \
    HOST=::
COPY --from=deps /app/package.json ./package.json
COPY server.js ./
COPY public ./public
RUN mkdir -p /app/data && chown -R node:node /app
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=4s --start-period=8s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:'+(process.env.PORT||3000)+'/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["node", "server.js"]
