export default () => {
const lA = 108, lS = 330, lO = 552, W = 184, r1 = 92, r2 = 208, r3 = 308, r4 = 408;
const edge = 'var(--cds-chart-axis)', accent = 'var(--cds-chart-categorical-1)', ink = 'var(--cds-text-primary)', quiet = 'var(--cds-text-secondary)';
const box = (x, y, h, main) => <rect x={x} y={y} width={W} height={h} rx='8' fill={main ? accent : 'none'} fillOpacity={main ? 0.12 : 1} stroke={main ? accent : edge} strokeWidth={main ? 2 : 1.25}/>;
return <svg viewBox='0 0 760 504' role='img' aria-label='The attacker sees the move at once and the server decides what it hits' fontSize='11.5'>
<defs><marker id='seq-arrow' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='6' markerHeight='6' orient='auto-start-reverse'><path d='M0 0L10 5L0 10z' fill={edge}/></marker></defs>
<text data-claude-text-id='title' x='24' y='34' fontSize='15' fontWeight='600' fill={ink}>The attacker sees the move at once; the server decides what it hits</text>
<text data-claude-text-id='lane-attacker' x={lA + W / 2} y='74' textAnchor='middle' fontSize='13' fontWeight='600' fill={ink}>Attacking player</text>
<text data-claude-text-id='lane-server' x={lS + W / 2} y='74' textAnchor='middle' fontSize='13' fontWeight='600' fill={ink}>Server or host</text>
<text data-claude-text-id='lane-others' x={lO + W / 2} y='74' textAnchor='middle' fontSize='13' fontWeight='600' fill={ink}>Other players</text>
<text data-claude-text-id='row-input' x='24' y={r1 + 48} fill={quiet}>1 Input</text>
<text data-claude-text-id='row-release' x='24' y={r2 + 40} fill={quiet}>2 Release</text>
<text data-claude-text-id='row-hit' x='24' y={r3 + 40} fill={quiet}>3 Hit</text>
<text data-claude-text-id='row-feedback' x='24' y={r4 + 40} fill={quiet}>4 Feedback</text>
<g data-claude-anchor='connectors' fill='none' stroke={edge} strokeWidth='1.25'>
<path d={`M${lA + W} ${r1 + 44}H${lS}`} markerEnd='url(#seq-arrow)'/>
<path d={`M${lS + W} ${r1 + 44}H${lO}`} markerEnd='url(#seq-arrow)'/>
<path d={`M${lS + W / 2} ${r1 + 88}V${r2}`} markerEnd='url(#seq-arrow)'/>
<path d={`M${lA + W} ${r2 + 36}H${lS}`} markerEnd='url(#seq-arrow)'/>
<path d={`M${lS + W} ${r2 + 36}H${lO}`} markerEnd='url(#seq-arrow)'/>
<path d={`M${lS + W / 2} ${r2 + 72}V${r3}`} markerEnd='url(#seq-arrow)'/>
<path d={`M${lS + W / 2} ${r3 + 72}V${r4}`} markerEnd='url(#seq-arrow)'/>
<path d={`M${lS} ${r4 + 36}H${lA + W}`} markerEnd='url(#seq-arrow)'/>
<path d={`M${lS + W} ${r4 + 36}H${lO}`} markerEnd='url(#seq-arrow)'/>
</g>
<g data-claude-anchor='attacker-start'>{box(lA, r1, 88, false)}
<text data-claude-text-id='a1-name' x={lA + 12} y={r1 + 24} fontSize='13' fontWeight='600' fill={ink}>Starts at once</text>
<text data-claude-text-id='a1-line1' x={lA + 12} y={r1 + 44} fill={ink}>Montage plays and energy</text>
<text data-claude-text-id='a1-line2' x={lA + 12} y={r1 + 60} fill={ink}>drops before the server</text>
<text data-claude-text-id='a1-line3' x={lA + 12} y={r1 + 76} fill={ink}>answers (prediction)</text>
</g>
<g data-claude-anchor='server-check'>{box(lS, r1, 88, false)}
<text data-claude-text-id='s1-name' x={lS + 12} y={r1 + 24} fontSize='13' fontWeight='600' fill={ink}>Checks the request</text>
<text data-claude-text-id='s1-line1' x={lS + 12} y={r1 + 44} fill={ink}>Cost, cooldown, state.</text>
<text data-claude-text-id='s1-line2' x={lS + 12} y={r1 + 60} fill={ink}>Confirms or rejects.</text>
</g>
<g data-claude-anchor='others-windup'>{box(lO, r1, 88, false)}
<text data-claude-text-id='o1-name' x={lO + 12} y={r1 + 24} fontSize='13' fontWeight='600' fill={ink}>See the wind-up</text>
<text data-claude-text-id='o1-line1' x={lO + 12} y={r1 + 44} fill={ink}>The montage replicates</text>
<text data-claude-text-id='o1-line2' x={lO + 12} y={r1 + 60} fill={ink}>to every other player</text>
</g>
<g data-claude-anchor='attacker-aim'>{box(lA, r2, 72, false)}
<text data-claude-text-id='a2-name' x={lA + 12} y={r2 + 24} fontSize='13' fontWeight='600' fill={ink}>Sends its aim</text>
<text data-claude-text-id='a2-line1' x={lA + 12} y={r2 + 44} fill={ink}>Traces from its camera,</text>
<text data-claude-text-id='a2-line2' x={lA + 12} y={r2 + 60} fill={ink}>shows a stand-in shot</text>
</g>
<g data-claude-anchor='server-spawn'>{box(lS, r2, 72, false)}
<text data-claude-text-id='s2-name' x={lS + 12} y={r2 + 24} fontSize='13' fontWeight='600' fill={ink}>Spawns the real shot</text>
<text data-claude-text-id='s2-line1' x={lS + 12} y={r2 + 44} fill={ink}>From an offset on the</text>
<text data-claude-text-id='s2-line2' x={lS + 12} y={r2 + 60} fill={ink}>capsule, not the hand</text>
</g>
<g data-claude-anchor='others-shot'>{box(lO, r2, 72, false)}
<text data-claude-text-id='o2-name' x={lO + 12} y={r2 + 24} fontSize='13' fontWeight='600' fill={ink}>Receive the shot</text>
<text data-claude-text-id='o2-line1' x={lO + 12} y={r2 + 44} fill={ink}>The shot replicates and</text>
<text data-claude-text-id='o2-line2' x={lO + 12} y={r2 + 60} fill={ink}>flies by its rules</text>
</g>
<g data-claude-anchor='server-hit'>{box(lS, r3, 72, true)}
<text data-claude-text-id='s3-name' x={lS + 12} y={r3 + 24} fontSize='13' fontWeight='600' fill={ink}>Decides the hit</text>
<text data-claude-text-id='s3-line1' x={lS + 12} y={r3 + 44} fill={ink}>Damage, pushback and</text>
<text data-claude-text-id='s3-line2' x={lS + 12} y={r3 + 60} fill={ink}>hit-stun, from the data</text>
</g>
<g data-claude-anchor='attacker-feedback'>{box(lA, r4, 72, false)}
<text data-claude-text-id='a4-name' x={lA + 12} y={r4 + 24} fontSize='13' fontWeight='600' fill={ink}>Plays the feedback</text>
<text data-claude-text-id='a4-line1' x={lA + 12} y={r4 + 44} fill={ink}>Held pose, shake, flash,</text>
<text data-claude-text-id='a4-line2' x={lA + 12} y={r4 + 60} fill={ink}>effect and sound</text>
</g>
<g data-claude-anchor='server-cue'>{box(lS, r4, 72, false)}
<text data-claude-text-id='s4-name' x={lS + 12} y={r4 + 24} fontSize='13' fontWeight='600' fill={ink}>Sends one cue</text>
<text data-claude-text-id='s4-line1' x={lS + 12} y={r4 + 44} fill={ink}>A Gameplay Cue goes to</text>
<text data-claude-text-id='s4-line2' x={lS + 12} y={r4 + 60} fill={ink}>every player</text>
</g>
<g data-claude-anchor='others-feedback'>{box(lO, r4, 72, false)}
<text data-claude-text-id='o4-name' x={lO + 12} y={r4 + 24} fontSize='13' fontWeight='600' fill={ink}>Play the same hit</text>
<text data-claude-text-id='o4-line1' x={lO + 12} y={r4 + 44} fill={ink}>Everyone sees and hears</text>
<text data-claude-text-id='o4-line2' x={lO + 12} y={r4 + 60} fill={ink}>the same result</text>
</g>
</svg>;
};
