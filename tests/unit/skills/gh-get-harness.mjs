export const harness = (res = { status: 0, stdout: '{}', stderr: '' }) => {
  const out = { calls: [], writes: [], errors: [] };
  const deps = {
    run: (args) => {
      out.calls.push(args);
      return res;
    },
    write: (t) => out.writes.push(t),
    error: (t) => out.errors.push(t)
  };
  return { out, deps };
};
