import { setupServer } from 'msw/node';

/** One msw server for every test; each test registers the Backend responses it needs with `server.use(...)`. */
export const server = setupServer();
