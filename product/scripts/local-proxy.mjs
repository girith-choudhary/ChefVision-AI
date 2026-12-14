#!/usr/bin/env node

import http from "node:http";
import net from "node:net";

const webPort = Number(process.env.WEB_PORT || 3000);
const apiPort = Number(process.env.API_PORT || 8000);
const proxyPort = Number(process.env.PROXY_PORT || 7100);

function proxyRequest(request, response) {
  const isApi = request.url === "/api" || request.url.startsWith("/api/");
  const targetPath = isApi ? request.url.replace(/^\/api/, "") || "/" : request.url;
  const targetPort = isApi ? apiPort : webPort;

  const upstream = http.request({
    host: "127.0.0.1",
    port: targetPort,
    path: targetPath,
    method: request.method,
    headers: {
      ...request.headers,
      host: `127.0.0.1:${targetPort}`,
    },
  }, upstreamResponse => {
    response.writeHead(upstreamResponse.statusCode, upstreamResponse.headers);
    upstreamResponse.pipe(response);
  });

  upstream.on("error", () => {
    if (!response.headersSent) response.writeHead(502);
    response.end(isApi ? "API unavailable" : "Web unavailable");
  });

  request.pipe(upstream);
}

function proxyUpgrade(request, socket, head) {
  const isApi = request.url === "/api" || request.url.startsWith("/api/");
  const targetPath = isApi ? request.url.replace(/^\/api/, "") || "/" : request.url;
  const targetPort = isApi ? apiPort : webPort;

  const upstream = net.connect(targetPort, "127.0.0.1", () => {
    const headerLines = [`GET ${targetPath} HTTP/1.1`];
    for (let index = 0; index < request.rawHeaders.length; index += 2) {
      if (request.rawHeaders[index].toLowerCase() !== "host") {
        headerLines.push(`${request.rawHeaders[index]}: ${request.rawHeaders[index + 1]}`);
      }
    }
    headerLines.push(`Host: 127.0.0.1:${targetPort}`, "", "");
    upstream.write(headerLines.join("\r\n"));
    if (head.length) upstream.write(head);
  });

  upstream.on("data", chunk => socket.write(chunk));
  upstream.on("error", () => socket.destroy());
  upstream.on("end", () => socket.end());
  socket.on("data", chunk => upstream.write(chunk));
  socket.on("error", () => upstream.destroy());
  socket.on("end", () => upstream.end());
}

http.createServer(proxyRequest)
  .on("upgrade", proxyUpgrade)
  .listen(proxyPort, "127.0.0.1", () => {
    console.log(`Local proxy ready on http://127.0.0.1:${proxyPort}`);
  });
