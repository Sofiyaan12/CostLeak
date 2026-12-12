import * as Select from '@radix-ui/react-select'
import { Check, ChevronDown } from 'lucide-react'

interface FilterOption {
  value: string
  label: string
}

interface FilterSelectProps {
  label: string
  value: string
  options: FilterOption[]
  onChange: (value: string) => void
}

export function FilterSelect({
  label,
  value,
  options,
  onChange,
}: FilterSelectProps) {
  return (
    <Select.Root
      value={value}
      onValueChange={onChange}
    >
      <Select.Trigger
        aria-label={label}
        className="cl-control cl-filter-trigger"
      >
        <span className="cl-filter-value">
          <Select.Value />
        </span>

        <Select.Icon asChild>
          <ChevronDown size={15} />
        </Select.Icon>
      </Select.Trigger>

      <Select.Portal>
        <Select.Content
          className="cl-filter-menu"
          position="popper"
          sideOffset={6}
          align="start"
          collisionPadding={12}
        >
          <Select.Viewport className="cl-filter-viewport">
            {options.map(option => (
              <Select.Item
                key={option.value}
                value={option.value}
                className="cl-filter-option"
              >
                <Select.ItemText>
                  {option.label}
                </Select.ItemText>

                <Select.ItemIndicator
                  className="cl-filter-check"
                >
                  <Check size={15} />
                </Select.ItemIndicator>
              </Select.Item>
            ))}
          </Select.Viewport>
        </Select.Content>
      </Select.Portal>
    </Select.Root>
  )
}
