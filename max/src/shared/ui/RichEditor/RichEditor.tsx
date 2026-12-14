import { useRef, useState } from 'react';
import styles from './RichEditor.module.css';

interface RichEditorProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function inline(text: string): string {
  return escapeHtml(text)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/~~([^~]+)~~/g, '<s>$1</s>')
    .replace(/(^|\s)\*([^*]+)\*/g, '$1<em>$2</em>')
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noreferrer">$1</a>');
}

export function renderMarkdown(text: string): string {
  const lines = text.split(/\r?\n/);
  const html: string[] = [];
  let listOpen = false;

  for (const line of lines) {
    const trimmed = line.trim();
    if (trimmed.startsWith('- ')) {
      if (!listOpen) {
        html.push('<ul>');
        listOpen = true;
      }
      html.push(`<li>${inline(trimmed.slice(2))}</li>`);
      continue;
    }
    if (listOpen) {
      html.push('</ul>');
      listOpen = false;
    }
    if (!trimmed) {
      html.push('<br />');
    } else if (trimmed.startsWith('### ')) {
      html.push(`<h4>${inline(trimmed.slice(4))}</h4>`);
    } else if (trimmed.startsWith('## ')) {
      html.push(`<h3>${inline(trimmed.slice(3))}</h3>`);
    } else if (trimmed.startsWith('# ')) {
      html.push(`<h2>${inline(trimmed.slice(2))}</h2>`);
    } else if (trimmed.startsWith('> ')) {
      html.push(`<blockquote>${inline(trimmed.slice(2))}</blockquote>`);
    } else {
      html.push(`<p>${inline(trimmed)}</p>`);
    }
  }
  if (listOpen) html.push('</ul>');
  return html.join('');
}

export function RichEditor({ value, onChange, placeholder }: RichEditorProps) {
  const ref = useRef<HTMLTextAreaElement>(null);
  const [preview, setPreview] = useState(false);

  function wrap(before: string, after = before) {
    const textarea = ref.current;
    if (!textarea) return;
    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const selected = value.slice(start, end) || 'текст';
    const next = `${value.slice(0, start)}${before}${selected}${after}${value.slice(end)}`;
    onChange(next);
    requestAnimationFrame(() => {
      textarea.focus();
      textarea.setSelectionRange(start + before.length, start + before.length + selected.length);
    });
  }

  function prefix(linePrefix: string) {
    const textarea = ref.current;
    if (!textarea) return;
    const start = textarea.selectionStart;
    const lineStart = value.lastIndexOf('\n', start - 1) + 1;
    onChange(`${value.slice(0, lineStart)}${linePrefix}${value.slice(lineStart)}`);
    requestAnimationFrame(() => {
      textarea.focus();
      textarea.setSelectionRange(start + linePrefix.length, start + linePrefix.length);
    });
  }

  return (
    <div className={styles.editor}>
      <div className={styles.toolbar}>
        <button type="button" title="Жирный" onClick={() => wrap('**')}>
          Ж
        </button>
        <button type="button" title="Курсив" onClick={() => wrap('*')}>
          К
        </button>
        <button type="button" title="Зачёркнутый" onClick={() => wrap('~~')}>
          Ч
        </button>
        <button type="button" title="Моно" onClick={() => wrap('`')}>
          {'</>'}
        </button>
        <button type="button" title="Заголовок" onClick={() => prefix('## ')}>
          H
        </button>
        <button type="button" title="Цитата" onClick={() => prefix('> ')}>
          Ц
        </button>
        <button type="button" title="Список" onClick={() => prefix('- ')}>
          •
        </button>
        <button type="button" title="Ссылка" onClick={() => wrap('[', '](https://)')}>
          Ссылка
        </button>
        <button
          type="button"
          className={preview ? styles.active : undefined}
          onClick={() => setPreview((current) => !current)}
        >
          {preview ? 'Редактор' : 'Просмотр'}
        </button>
      </div>

      {preview ? (
        <div
          className={styles.preview}
          dangerouslySetInnerHTML={{ __html: renderMarkdown(value || 'Пусто') }}
        />
      ) : (
        <textarea
          ref={ref}
          rows={9}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder ?? 'Текст публикации. Поддерживается разметка MAX.'}
        />
      )}
    </div>
  );
}
