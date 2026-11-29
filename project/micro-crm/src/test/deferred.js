// Promesa que la prueba resuelve cuando quiere (para simular respuestas que llegan en desorden)
export const deferred = () => {
  let resolve;
  const promise = new Promise((r) => {
    resolve = r;
  });
  return { promise, resolve };
};
