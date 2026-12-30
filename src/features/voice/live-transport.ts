export type LiveConnectParameters<TTransport> = Readonly<{
  transport: TTransport;
}>;

/**
 * Builds the body parameters for interactions.connect.
 * API version routing is configured on GoogleGenAI({ apiVersion: "v1beta" }),
 * not sent as an additional field in this request body.
 */
export function createLiveConnectParameters<TTransport>(
  transport: TTransport
): LiveConnectParameters<TTransport> {
  return { transport };
}
