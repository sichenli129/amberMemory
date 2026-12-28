"use strict";
(function (A) {
  const h = A.h;
  const labels = {goal: "目标", requirements: "要求", progress: "整体进度", done: "最近变更",
    next_step: "下一步", decisions: "决策与理由", blockers: "阻塞与弯路", verified: "验证", refs: "相关文件"};
  const button = (text, onclick) => h("button", {class: "btn btn-sm me-2", onclick}, text);
  const notes = obj => Object.entries(obj).filter(([,v]) => v).map(([k,v]) =>
    h("p", {class: "text-break"}, h("strong", null, labels[k] + "　"), v));
  let selected = "", start = 0, offset = 0;

  function documentCard(name, data, reload) {
    const doc = data.document;
    const list = h("div", {class: "my-2"});
    const content = h("div");
    const error = h("div", {class: "text-danger", role: "alert"});
    let request = 0;
    const run = async fn => {
      error.textContent = "";
      try { await fn(); } catch (e) { error.textContent = String(e); }
    };
    function edit(row) {
      const id = h("input", {class: "form-control", value: row.section || "", disabled: !!row.section,
        placeholder: "例如 01-model，限小写英文、数字、下划线和短横线", maxlength: 40});
      const title = h("input", {class: "form-control", value: row.title || "", maxlength: 80});
      const body = h("textarea", {class: "form-control mb-2", rows: 12, value: row.body || "", maxlength: 12000});
      A.clear(content).append(h("label", {class: "d-block"}, "章节 ID", id),
        h("label", {class: "d-block"}, "标题", title),
        h("label", {class: "d-block"}, "Markdown 正文 · 最多 12,000 字符，请勿写入密钥", body),
        button("保存章节", () => run(async () => {
          await A.api("work_chapter", name, id.value, row.version || 0, title.value, body.value);
          reload();
        })), button("取消", () => A.clear(content)));
    }
    function read(id, version = 0) {
      const mine = ++request;
      return run(async () => {
        const row = await A.api("work_read", name, id, version);
        if (mine !== request) return;
        A.clear(content).append(h("h3", null, row.title),
          h("p", {class: "text-secondary"}, "v" + row.version + " · " + row.agent + " · " + A.when(row.at)),
          h("pre", {class: "text-wrap text-break"}, row.body),
          h("div", null, row.version > 1 ? button("上一版", () => read(id, row.version - 1)) : null,
            row.version < row.latest ? button("最新版", () => read(id)) :
              data.archived ? null : button("编辑章节", () => edit(row))));
      });
    }
    function outline(i) {
      const mine = ++request;
      return run(async () => {
        const page = await A.api("work_outline", name, i);
        if (mine !== request) return;
        A.clear(content);
        A.clear(list).append(h("div", null, page.sections.map(row =>
          h("div", {class: "mb-2"}, button(row.title, () => read(row.section)),
            row.section + " · v" + row.version + " · " + row.chars + " 字符")),
          i ? button("上一页", () => outline(i - 20)) : null,
          page.next ? button("下一页", () => outline(page.next)) : null));
      });
    }
    return A.card("详细交接文档 · " + doc.sections + " 章", h("div", {class: "card-body"},
      h("p", null, doc.location),
      h("p", {class: "text-secondary"}, "先读摘要。信息不足时查看目录，只读相关章节。接手时不加载正文。重大变化或明确要求时，只更新受影响章节。"),
      doc.sections ? button("查看目录", () => outline(0)) : "暂无章节　",
      data.archived ? null : button("新建章节", () => { request++; edit({}); }),
      list, content, error));
  }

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
        documentCard(name, data, reload),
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
