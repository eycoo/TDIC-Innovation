export function run(order, closed, locked) {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL("worker.js", document.baseURI), {
      type: "module",
    });
    worker.onmessage = ({ data }) => {
      worker.terminate();
      if (data.error) reject(data.error);
      else resolve(data.result);
    };
    worker.onerror = (error) => {
      worker.terminate();
      reject(error.message);
    };
    // wasm-bindgen's &[u8] borrows linear memory. Clone only the schedule.
    worker.postMessage({ order: order.slice(), closed, locked });
  });
}

export function download(text, file) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([text], { type: "text/csv;charset=utf-8" }),
  );
  link.download = file;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1500);
}

export function printDraft() {
  requestAnimationFrame(() => window.print());
}
