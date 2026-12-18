// Small replacement for Next.js metadata: sets the title, description, theme colour and the
// <html>/<body> classes for the page that is on screen.
import { useEffect } from "react";

function setMeta(name, content) {
  let el = document.head.querySelector(`meta[name="${name}"]`);
  if (!el) {
    el = document.createElement("meta");
    el.setAttribute("name", name);
    document.head.appendChild(el);
  }
  el.setAttribute("content", content);
}

export function usePageMeta({ title, description, themeColor, htmlClass = "", bodyClass = "" }) {
  useEffect(() => {
    document.title = title;
    if (description) setMeta("description", description);
    if (themeColor) setMeta("theme-color", themeColor);
    const html = htmlClass.split(" ").filter(Boolean);
    const body = bodyClass.split(" ").filter(Boolean);
    document.documentElement.classList.add(...html);
    document.body.classList.add(...body);
    return () => {
      document.documentElement.classList.remove(...html);
      document.body.classList.remove(...body);
    };
  }, [title, description, themeColor, htmlClass, bodyClass]);
}
