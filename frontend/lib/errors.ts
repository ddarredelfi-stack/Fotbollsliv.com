/** The server said no, or did not answer at all (then there is no status) */
export class ApiError extends Error {
  constructor(readonly status?: number, readonly detail?: string) {
    super(detail ?? `Status ${status}`);
  }
}

/** What to tell the user when a request has failed */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.detail) return error.detail;
    if (!error.status) return 'Kunde inte nå servern. Kontrollera internetanslutningen och försök igen.';
  }
  return 'Något gick fel. Försök igen om en stund.';
}

export function errorStatus(error: unknown): number | undefined {
  return error instanceof ApiError ? error.status : undefined;
}

/** The server answered that the request itself is wrong (4xx), so trying again does not help */
export function isRejected(error: unknown): boolean {
  const status = errorStatus(error);
  return status !== undefined && status < 500;
}
