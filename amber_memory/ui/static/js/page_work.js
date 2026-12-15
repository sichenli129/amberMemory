"use strict";
(function (A) {
  const h = A.h;
  const labels = {goal: "目标", requirements: "要求", progress: "整体进度", done: "最近变更",
    next_step: "下一步", decisions: "决策与理由", blockers: "阻塞与弯路", verified: "验证", refs: "相关文件"};
  const button = (text, onclick) => h("button", {class: "btn btn-sm me-2", onclick}, text);
  const notes = obj => Object.entries(obj).filter(([,v]) => v).map(([k,v]) =>
    h("p", {class: "text-break"}, h("strong", null, labels[k] + "　"), v));
  let selected = "", start = 0, offset = 0;

  A.pages.work = {
    title: "Work", icon: "file-text",
    async render(main, reload) {
      const change = (name, i) => { selected = name; offset = i; reload(); };
      const page = i => { start = i; reload(); };
      if (!selected) {
        const rows = await A.api("work_projects", start);
        return A.card("项目交接", h("div", {class: "card-body"},
          rows.length ? rows.map(r => h("div", {class: "mb-3 text-break"},
            button(r.name, () => change(r.name, 0)), r.archived ? "已归档 · " : "",
            "r" + r.rev + " · " + A.when(r.updated))) :
            h("p", null, start ? "已到末尾" : "在对话中说「请在 amberMemory 创建项目，并记录以下目标……」"),
          start ? button("上一页", () => page(start - 20)) : null,
          rows.length === 20 ? button("下一页", () => page(start + 20)) : null,
          button("刷新", reload)));
      }
      const name = selected;
      const data = await A.api("work_detail", name, offset);
      const error = h("div", {class: "text-danger"});
      const editor = h("div", {class: "mt-3"});
      const save = async (...args) => {
        try { await A.api(...args); change("", 0); }
        catch (e) { error.textContent = String(e); }
      };
      function correct() {
        A.clear(editor);
        const fields = {};
        for (const [key, label] of Object.entries(labels)) {
          if (key === "done") continue;
          fields[key] = h("textarea", {class: "form-control mb-2", value: data.state[key] || ""});
          editor.append(h("label", {class: "d-block"}, label, fields[key]));
        }
        editor.append(button("保存修正", () => save("work_correct", name, data.rev,
          Object.fromEntries(Object.entries(fields).map(([k,v]) => [k,v.value])))));
      }
      return [
        A.card(name + " · r" + data.rev, h("div", {class: "card-body"},
          data.pending_sessions ? A.badge("有未确认的编辑，请核对文件", "orange") : null,
          notes(data.state), button("返回", () => change("", 0)), button("刷新", reload),
          data.archived ? button("恢复", () => save("work_archive", name, false)) :
            [button("修正", correct), button("归档", () => save("work_archive", name, true))],
          editor, error)),
        A.card("交接历史", h("div", {class: "card-body"}, data.history.map(r =>
          h("details", {class: "mb-3"}, h("summary", null,
            "r" + r.rev + " · " + r.agent + " · " + A.when(r.at) + " · " + r.delta.done),
            notes(r.delta))),
          offset ? button("较新", () => change(name, offset - 5)) : null,
          offset + 5 < data.rev ? button("更早", () => change(name, offset + 5)) : null))
      ];
    }
  };
})(window.Amber);
