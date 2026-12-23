// Three original landmarks share a layered landscape. The course id fixes its palette.
const silhouettes = [
  'M-42 0h84v-4H29l-8-16-2-41 5-7v-5l-8-6-3-17-5 9-8-35-8 35-5-9-3 17-8 6v5l5 7-2 41-8 16h-13z M-4-67l4-9 4 9v27l-4 6-4-6z',
  'M-67 0h134v-8H54v-9H38v-20h-8v-22h-5v-16h-5v25H12v-35l-5-8-7-24-7 24-5 8v35h-8v-25h-5v16h-5v22h-8v20h-16v9h-13z M-4-12v-18l4-7 4 7v18z',
  'M-74 0v-13h14v-56h-5v-8h15v-9h19v-5h28v8h25v-4h26v15h12v8h-5v55h14V0H31v-34a33 33 0 0 0-66 0V0z M-51-25v-34h6v34z M41-25v-34h6v34z',
]
export function Landscape({ scene = 0 }: { scene?: number }) {
  const center = [405, 295, 205][scene]
  return (
    <svg
      className={'landscape vista-' + scene}
      viewBox="0 0 640 245"
      aria-hidden="true"
      preserveAspectRatio="xMidYMid slice"
    >
      <circle cx={center - 66} cy="96" r="58" fill="#fffbe1" />
      <g fill="none" stroke="#fffbe1" opacity=".65">
        <circle cx={center - 66} cy="96" r="66" />
        <circle cx={center - 66} cy="96" r="70" />
        <path d="M0 93h640M0 98h215m165 0h200" />
      </g>
      <path
        fill="white"
        opacity=".48"
        d="M20 68h162l-44-4-23-7-24 6-7-2zM369 54h235l-80-6-24-9-46 10zM272 119H24l114-8z"
      />
      <path
        fill="currentColor"
        opacity=".18"
        d="M0 58l74 43 42-20 11 4 60-51 27 31 12-5 51 46 35-7 39 20 88-44 11 3 52-37 21 24 17-3 44 27 56-32v188H0z"
      />
      <path
        opacity=".55"
        fill="#fffcef"
        d="m154 62 33-28 27 31-21-12 5 13-18-16-2 10-3-7zm316 2 32-23 21 24-19-12 6 16-15-13z"
      />
      <path
        fill="currentColor"
        opacity=".31"
        d="M0 86l104 46 38-4 68 25 42-24 44 11 54-26 66 23 42-3 70-48 34 11 78-22v170H0z"
      />
      <path
        fill="currentColor"
        opacity=".43"
        d="M0 134l92-8 47 26 38-3 98 29 180-57 57 24 45-9 83-37v136H0z"
      />
      <path fill="#fffbe6" opacity=".56" d="M0 163h640v82H0z" />
      <g transform={'translate(' + center + ' 164)'} fill="currentColor">
        <path fillRule="evenodd" d={silhouettes[scene]} />
        <path d="M-156 17l46-9 27 1 17-9 39-2 23-6 27 4 32 2 25 9 20 1 43 9z" />
        <path d="M-66 20h152l-71 4 40 3h-95l27-3z" opacity=".56" />
      </g>
      <g fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M97 75q8-1 12 5 2-7 10-9m-32-9q5 0 7 3 2-5 7-5m399 19q9 0 14 7 4-10 16-10m-3-12q7 0 10 4 2-6 7-6" />
      </g>
      <path
        d="M0 132l45 26 46 6 52 24 54 5 50 17-132 3 210 6 93-5-57-3 91-14 71-27 53-6 64-36v117H0z"
        fill="currentColor"
        opacity=".74"
      />
      <g fill="currentColor">
        {Array.from({ length: 54 }, (_, i) => {
          const x = i % 2 ? i * 3.55 : 640 - i * 3.55
          const y = 166 + Math.min(x, 640 - x) * 0.34
          const h = (1 - Math.min(x, 640 - x) / 230) * (36 + 27 * Math.sin(i * 27) + 17 * Math.cos(i))
          return (
            <path
              key={i}
              transform={'translate(' + x + ' ' + y + ') scale(' + h / 60 + ')'}
              d="M0-65l-7 26 4-2-9 17 6-2-9 19 12-3V7h6v-17l12 3-9-19 6 2-9-17 4 2z"
            />
          )
        })}
        <path d="M0 151l82 33 42 8 63 31 64 8 109 7 108-17 94-44 24 1 54-29v96H0z" />
      </g>
    </svg>
  )
}
