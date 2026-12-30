import { setupServer } from "msw/node";

export const server = setupServer();
export const authUrl = (path: string) =>
  new URL(`/api/v1/auth/${path}`, window.location.origin).href;
