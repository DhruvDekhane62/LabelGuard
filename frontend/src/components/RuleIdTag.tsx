export function RuleIdTag({ ruleId }: { ruleId: string }) {
  return (
    <code className="inline-block font-mono text-xs px-2 py-0.5 rounded-md bg-bg border border-border text-mint">
      {ruleId}
    </code>
  );
}
