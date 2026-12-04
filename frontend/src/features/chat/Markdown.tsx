import type { ElementType, ReactNode } from 'react';
import ReactMarkdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';

// Answer text can contain text from source data (REQ-069): raw HTML is skipped and only these link schemes survive.
const SAFE_URL = /^(https?:|mailto:)/i;
const urlTransform = (url: string) => (SAFE_URL.test(url) ? url : '');

interface Props {
  node?: unknown;
  className?: string;
  children?: ReactNode;
  href?: string;
}
const omitNode = ({ node, ...rest }: Props) => {
  void node;
  return rest;
};

// An element with token classes; the markdown `node` prop is not a DOM attribute.
const styled = (Tag: ElementType, cls: string) =>
  function Styled(props: Props) {
    const { className, ...rest } = omitNode(props);
    return <Tag className={`${cls} ${className ?? ''}`.trim()} {...rest} />;
  };

const components: Components = {
  // An image shows as its alt text: the browser never fetches a URL the model wrote (REQ-069).
  img: ({ alt }) => <span>{alt}</span>,
  p: styled('p', 'text-body'),
  ul: styled('ul', 'list-disc space-y-1 pl-6 text-body'),
  ol: styled('ol', 'list-decimal space-y-1 pl-6 text-body'),
  // An answer never has a page h1: levels 1 to 3 render one level smaller.
  h1: styled('h3', 'mt-2 first:mt-0 text-heading-3'),
  h2: styled('h4', 'mt-2 first:mt-0 text-body-lg font-semibold'),
  h3: styled('h5', 'mt-2 first:mt-0 text-label font-semibold'),
  blockquote: styled('blockquote', 'border-l-2 border-border-strong pl-4 text-text-secondary'),
  thead: styled('thead', 'bg-bg-subtle'),
  tr: styled('tr', 'border-t border-border-default first:border-t-0'),
  th: styled('th', 'px-4 py-2 font-mono text-caption font-medium uppercase text-text-secondary'),
  td: styled('td', 'px-4 py-3 text-text-primary'),
  pre: styled('pre', 'overflow-x-auto rounded-md border border-border-default bg-bg-subtle p-3'),
  code: styled('code', 'font-mono text-code'),
  table: (props) => {
    const Table = styled('table', 'w-full text-left text-body');
    return (
      <div className="overflow-x-auto rounded-md border border-border-default">
        <Table {...props} />
      </div>
    );
  },
  a: (props) => {
    const { href, children } = omitNode(props);
    return href ? (
      <a href={href} target="_blank" rel="noopener noreferrer" className="text-text-link underline">
        {children}
      </a>
    ) : (
      <span>{children}</span>
    );
  },
};

export function Markdown({ children }: { children: string }) {
  return (
    <div className="flex flex-col gap-3">
      <ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml urlTransform={urlTransform} components={components}>
        {children}
      </ReactMarkdown>
    </div>
  );
}
