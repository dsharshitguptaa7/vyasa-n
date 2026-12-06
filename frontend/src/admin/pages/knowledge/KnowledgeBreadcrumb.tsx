import React from 'react';
import { Link } from 'react-router-dom';

export interface KnowledgeBreadcrumbItem {
  label: string;
  to?: string;
  ariaLabel?: string;
}

interface KnowledgeBreadcrumbProps {
  items: KnowledgeBreadcrumbItem[];
  className?: string;
  currentClassName?: string;
}

/**
 * Semantic, keyboard-accessible breadcrumb trail for AI Knowledge Centre pages.
 */
export const KnowledgeBreadcrumb: React.FC<KnowledgeBreadcrumbProps> = ({
  items,
  className = '',
  currentClassName = '',
}) => {
  return (
    <nav aria-label="Knowledge Centre breadcrumb" className={className}>
      <ol className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-primary list-none m-0 p-0">
        {items.map((item, idx) => {
          const isLast = idx === items.length - 1;
          return (
            <React.Fragment key={`${item.label}-${idx}`}>
              {idx > 0 && (
                <li aria-hidden="true" className="select-none">
                  /
                </li>
              )}
              <li>
                {item.to && !isLast ? (
                  <Link
                    to={item.to}
                    aria-label={item.ariaLabel}
                    className="hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-sm"
                  >
                    {item.label}
                  </Link>
                ) : (
                  <span
                    aria-current={isLast ? 'page' : undefined}
                    className={isLast ? currentClassName : undefined}
                  >
                    {item.label}
                  </span>
                )}
              </li>
            </React.Fragment>
          );
        })}
      </ol>
    </nav>
  );
};
