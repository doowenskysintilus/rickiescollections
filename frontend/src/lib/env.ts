// Server settings come from the environment. The development fallback is used only outside
// production: a production server without the variable fails instead of calling a wrong address.
export function setting(name: string, developmentDefault: string): string {
  const value = process.env[name];
  if (value) return value;
  const building = process.env.NEXT_PHASE === "phase-production-build";
  if (process.env.NODE_ENV === "production" && !building) {
    throw new Error(`${name} must be set in the environment.`);
  }
  return developmentDefault;
}

export const API_URL = setting("API_URL", "http://127.0.0.1:5000/api/v1");
export const STORE_DOMAIN = setting("STORE_DOMAIN", "localhost:3000");
