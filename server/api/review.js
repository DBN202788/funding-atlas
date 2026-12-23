import { route } from "../lib/deps.js";
import { review } from "../lib/handlers.js";

export const config = { maxDuration: 300 };
export default route(review, { methods: ["POST"] });
