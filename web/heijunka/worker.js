import init, { calculate } from "./pkg/heijunka.js";
const ready = init();
self.onmessage = async ({ data }) => {
  try {
    await ready;
    self.postMessage({
      result: calculate(data.order, data.closed, data.locked),
    });
  } catch (error) {
    self.postMessage({ error: String(error) });
  }
};
