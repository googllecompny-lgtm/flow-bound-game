export default () => {
const x0 = 24, bw = 136, gap = 8, by = 60, bh = 120, gy = 206;
const edge = 'var(--cds-chart-axis)', accent = 'var(--cds-chart-categorical-1)', ink = 'var(--cds-text-primary)', quiet = 'var(--cds-text-secondary)';
const bx = i => x0 + i * (bw + gap);
const band = i => <rect x={bx(i)} y={by} width={bw} height={bh} rx='8' fill='none' stroke={edge} strokeWidth='1.25'/>;
const gate = (i, main) => <path d={`M${bx(i) + bw - 10} ${gy - 8}l8 8l-8 8l-8 -8z`} fill={main ? accent : edge}/>;
return <svg viewBox='0 0 760 292' role='img' aria-label='Public alpha is five phases and about 10 to 14 months away' fontSize='11.5'>
<text data-claude-text-id='title' x='24' y='34' fontSize='15' fontWeight='600' fill={ink}>Public alpha is five phases and about 10 to 14 months away</text>
<g data-claude-anchor='gate-line'><line x1={x0} x2={x0 + 5 * bw + 4 * gap} y1={gy} y2={gy} stroke={edge} strokeWidth='1.25'/></g>
<g data-claude-anchor='phase-spike'>{band(0)}
<text data-claude-text-id='p0-name' x={bx(0) + 12} y={by + 24} fontSize='13' fontWeight='600' fill={ink}>Learning spike</text>
<text data-claude-text-id='p0-time' x={bx(0) + 12} y={by + 44} fill={quiet}>4 to 6 weeks</text>
<text data-claude-text-id='p0-line1' x={bx(0) + 12} y={by + 68} fill={ink}>Throwaway tests of</text>
<text data-claude-text-id='p0-line2' x={bx(0) + 12} y={by + 84} fill={ink}>code, animation</text>
<text data-claude-text-id='p0-line3' x={bx(0) + 12} y={by + 100} fill={ink}>and effects</text>
{gate(0, false)}
<text data-claude-text-id='g0-line1' x={bx(0) + bw} y={gy + 28} textAnchor='end' fill={quiet}>Holds at 150 ms</text>
<text data-claude-text-id='g0-line2' x={bx(0) + bw} y={gy + 44} textAnchor='end' fill={quiet}>simulated lag</text>
</g>
<g data-claude-anchor='phase-preproduction'>{band(1)}
<text data-claude-text-id='p1-name' x={bx(1) + 12} y={by + 24} fontSize='13' fontWeight='600' fill={ink}>Pre-production</text>
<text data-claude-text-id='p1-time' x={bx(1) + 12} y={by + 44} fill={quiet}>3 to 4 weeks</text>
<text data-claude-text-id='p1-line1' x={bx(1) + 12} y={by + 68} fill={ink}>Decisions, name,</text>
<text data-claude-text-id='p1-line2' x={bx(1) + 12} y={by + 84} fill={ink}>pipeline, element</text>
<text data-claude-text-id='p1-line3' x={bx(1) + 12} y={by + 100} fill={ink}>one on paper</text>
{gate(1, false)}
<text data-claude-text-id='g1-line1' x={bx(1) + bw} y={gy + 28} textAnchor='end' fill={quiet}>Design and name</text>
<text data-claude-text-id='g1-line2' x={bx(1) + bw} y={gy + 44} textAnchor='end' fill={quiet}>signed off</text>
</g>
<g data-claude-anchor='phase-prototype'>{band(2)}
<text data-claude-text-id='p2-name' x={bx(2) + 12} y={by + 24} fontSize='13' fontWeight='600' fill={ink}>Prototype</text>
<text data-claude-text-id='p2-time' x={bx(2) + 12} y={by + 44} fill={quiet}>10 to 14 weeks</text>
<text data-claude-text-id='p2-line1' x={bx(2) + 12} y={by + 68} fill={ink}>One element in</text>
<text data-claude-text-id='p2-line2' x={bx(2) + 12} y={by + 84} fill={ink}>both net modes,</text>
<text data-claude-text-id='p2-line3' x={bx(2) + 12} y={by + 100} fill={ink}>friends by invite</text>
{gate(2, false)}
<text data-claude-text-id='g2-line1' x={bx(2) + bw} y={gy + 28} textAnchor='end' fill={quiet}>Ten rounds over</text>
<text data-claude-text-id='g2-line2' x={bx(2) + bw} y={gy + 44} textAnchor='end' fill={quiet}>the real internet</text>
</g>
<g data-claude-anchor='phase-slice'>{band(3)}
<text data-claude-text-id='p3-name' x={bx(3) + 12} y={by + 24} fontSize='13' fontWeight='600' fill={ink}>Vertical slice</text>
<text data-claude-text-id='p3-time' x={bx(3) + 12} y={by + 44} fill={quiet}>10 to 14 weeks</text>
<text data-claude-text-id='p3-line1' x={bx(3) + 12} y={by + 68} fill={ink}>Element one fully</text>
<text data-claude-text-id='p3-line2' x={bx(3) + 12} y={by + 84} fill={ink}>finished, with a</text>
<text data-claude-text-id='p3-line3' x={bx(3) + 12} y={by + 100} fill={ink}>training room</text>
{gate(3, false)}
<text data-claude-text-id='g3-line1' x={bx(3) + bw} y={gy + 28} textAnchor='end' fill={quiet}>10 to 30 outside</text>
<text data-claude-text-id='g3-line2' x={bx(3) + bw} y={gy + 44} textAnchor='end' fill={quiet}>players complete</text>
</g>
<g data-claude-anchor='phase-alpha'>{band(4)}
<text data-claude-text-id='p4-name' x={bx(4) + 12} y={by + 24} fontSize='13' fontWeight='600' fill={ink}>Alpha build</text>
<text data-claude-text-id='p4-time' x={bx(4) + 12} y={by + 44} fill={quiet}>10 to 14 weeks</text>
<text data-claude-text-id='p4-line1' x={bx(4) + 12} y={by + 68} fill={ink}>Second element,</text>
<text data-claude-text-id='p4-line2' x={bx(4) + 12} y={by + 84} fill={ink}>onboarding, store</text>
<text data-claude-text-id='p4-line3' x={bx(4) + 12} y={by + 100} fill={ink}>page, legal items</text>
{gate(4, true)}
<text data-claude-text-id='g4-line1' x={bx(4) + bw} y={gy + 28} textAnchor='end' fontWeight='600' fill={ink}>Public alpha</text>
<text data-claude-text-id='g4-line2' x={bx(4) + bw} y={gy + 44} textAnchor='end' fill={quiet}>on Steam</text>
</g>
<text data-claude-text-id='note' x='24' y={gy + 72} fill={quiet}>Each diamond is the test that ends its phase. Bands are not to scale; all durations are estimates.</text>
</svg>;
};
