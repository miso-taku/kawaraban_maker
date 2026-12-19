// 紙面の文字のはみ出し・重なりを測る（QA-03）. page.evaluate で関数として評価する.
() => {
  const elements = Array.from(document.querySelectorAll("[data-element]"));
  const overflowing = [];
  const textRects = new Map();

  for (const element of elements) {
    const name = element.dataset.element;
    if (
      element.scrollWidth > element.clientWidth + 1 ||
      element.scrollHeight > element.clientHeight + 1
    ) {
      overflowing.push(name);
    }
    // 枠ではなく、文字の実際の範囲で重なりを測る
    const range = document.createRange();
    range.selectNodeContents(element);
    const rect = range.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0) {
      textRects.set(name, rect);
    }
  }

  const overlapping = new Set();
  const entries = Array.from(textRects.entries());
  for (let i = 0; i < entries.length; i++) {
    for (let j = i + 1; j < entries.length; j++) {
      const [nameA, a] = entries[i];
      const [nameB, b] = entries[j];
      const width = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const height = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (width >= 1 && height >= 1) {
        overlapping.add(nameA);
        overlapping.add(nameB);
      }
    }
  }

  const canvas = document.querySelector(".canvas");
  return {
    overflowing,
    overlapping: Array.from(overlapping),
    width: canvas ? Math.round(canvas.getBoundingClientRect().width) : 0,
    height: canvas ? Math.round(canvas.getBoundingClientRect().height) : 0,
  };
}
