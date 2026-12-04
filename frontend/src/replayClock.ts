// Plain, provided object: high-frequency clock never enters Vue reactivity.
export const replayClockKey = Symbol('pvcomm-replay-clock')
export type ReplayClock = { cursorNs: string; playing: boolean }
