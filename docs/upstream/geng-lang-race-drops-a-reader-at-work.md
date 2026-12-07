# A race drops a reader that is still at work on its answer

**Repository:** `geng-lang` (Gilbert's own).

**Found against:** the C runtime (`packages/c-backend/runtime/geng_rt.c`)
as of 2026-12-06, through puritty 0.4.0 (`ssh-client.md` SC49). Not filed
yet: Gilbert will take it up in geng-lang later.

**Taken up** in geng-lang on 2026-12-07 as Dnene122 (`releasing.md`
§RL19). Its first and second options are built on all three schedulers,
with one this write-up did not have. A branch that steps a reader's answer
commits its race, and its siblings are cancelled then. A race whose branch
did only pure work after its read carries the give-back out (the second). So both shapes below lose nothing now.
What is left is an inner race whose branch acts on its item before the outer
race kills it, which geng-lang's register keeps. `Backend.geng`'s rule, a
reader's answer and pure work, still holds, and it is what that case needs.

## Summary

This is not a defect. geng-lang does what D377 says. The rule is easy to
break without seeing it, and puritty broke it. A process killed
by a race gives back a reader's answer it has not stepped
(`raw_kill`, `answer_giving_back`). Once it has stepped the answer, the
item is read (`m1b-bracket.md`, D377's amendment). So a raced task is safe
only when nothing after `Source.next`, `File.read` or the like waits:
`Task.map` is safe, and an `andThen` into any binding is not. These
lose the item when a sibling settles in the next round:

```
-- the emit is a binding: the process waits a round for it
Source.next s |> Task.andThen (\x -> Source.emit acks n |> Task.map (\_ -> x))

-- a nested race answers the outer process with a plain succeed
Task.race (Source.next a) [ Source.next b ]
```

Nothing warns about either. puritty's window lost about half of 8 MB
through the first in a test made to show it (`flow-raced`, SC49), and in
use, one lost `%end` froze a tmux window.

## What geng-lang could do

1. **Say it where `Task.race` is documented.** A branch that reads must
   be the read and pure work after it. To do more, return the item and
   act on it once the race has answered.
2. **Carry the give-back through a scope.** `settle` in a race could
   answer its waiter with `answer_giving_back`, its give-back being the
   winning child's, while that child's answer came straight from a reader
   and only pure frames ran after it. A nested race of readers would then
   lose nothing when the outer race drops it.
3. **A check.** The compiler, or `explore`, could flag a task given to
   `Task.race` in which a reader's answer is followed by a binding. That
   is the shape behind both losses above.
4. **Or a give-back for a process at work.** A killed process whose last
   reader's answer was stepped, and which has not settled since, could
   give it back. That needs the answer kept on the process until it
   settles, and some way to undo effects already done, such as the emit
   above. So it is likely the hardest of the four, and the one that would
   change the most.

The first is cheap. The second and third cover puritty's two cases.
