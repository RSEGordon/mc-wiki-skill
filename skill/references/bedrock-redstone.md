# Bedrock Edition Redstone — Key Differences from Java

> Source: Minecraft Wiki Piston page + community knowledge
> For deep Bedrock redstone circuits, use this reference

## Piston Timing (Core)

| Action | Start Delay | Movement | Total |
|--------|-------------|----------|-------|
| Extend | 2 ticks | 2gt | **4gt** |
| Retract | 1 tick | 2gt | **3gt** |

**Why asymmetric**: Bedrock piston checks power on the tick AFTER the previous extension completes. Retraction fires immediately when power drops (1 tick delay), but extension waits 2 ticks (must fully process power-on signal).

## Impact on Circuit Design

This asymmetry is the basis for Bedrock piston ladders:
- Extension > retraction creates a consistent delay
- 1gt vs 2gt delay difference can be used for pulse narrowing
- Works because Bedrock quasi-connectivity does NOT exist (unlike Java)

## Key Bedrock-Specific Behaviors

| Behavior | BE | JE |
|----------|----|----|
| Quasi-connectivity | ❌ No | ✅ Yes |
| Block entity containers pushable | ✅ Yes | ❌ No |
| Comparator reads through piston | ✅ Yes | ❌ No |
| Soft inversion (torch toggle) | ✅ Yes | ❌ No |

## Soft Inversion (BE only)

When a piston with attached redstone torch is powered, the torch turns OFF. When depowered, torch turns ON. This lets you toggle torch states from farther distances than in Java.

## Common Build Patterns

- **Piston extender**: 2-tick delay on extension, 1-tick on retraction → sticky piston pulls back 1 tick
- **Horizontal piston door**: relies on the 2-tick start delay
- **Tape line**: alternation of 4gt / 3gt delays creates a controlled propagation speed

## Sources

- [Minecraft Wiki Piston](https://minecraft.wiki/w/Piston)
- [Feedback.minecraft.net — piston timing](https://feedback.minecraft.net/hc/en-us/community/posts/360060221652-Pistons-should-finish-moving-blocks-before-other-pistons-start-bedrock)