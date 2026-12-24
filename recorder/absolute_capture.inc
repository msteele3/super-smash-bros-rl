// Capture the standard module's hit_absolute call; preserve its return value and all arguments.
using HitAbsolute = unsigned long (*)(void*, int, unsigned, const Vec*, int, int);
HitAbsolute original_absolute;
struct AbsoluteCall {
    unsigned long session, begins, collisions, ends, attribute;
    unsigned owner, target;
    int kind, group, arg4, arg5;
    float power;
    int angle, growth, fixed, base;
    Vec position;
};
static_assert(sizeof(AbsoluteCall) == 96);
// The legacy limit admits the last aligned record starting below 8 MiB.
JournalFile absolute_journal{"sd:/libultimate/absolute-calls.bin", ((8L * 1024 * 1024 + 95) / 96) * 96};
unsigned long observe_absolute(void* module, int kind, unsigned target, const Vec* point, int arg4,
                               int arg5) {
    // The original method exits immediately for the invalid object ID or a disabled definition.
    if (target != 0x50000000 && point && kind >= 0 && kind < 32 &&
        at<unsigned long>(module, 0) == image_base + 0x405b3d0) {
        auto entries = at<const char*>(module, 0x78);
        auto owner = at<const void*>(module, 8);
        if (entries && owner) {
            auto e = entries + 0x140 * kind;
            if (at<unsigned char>(e, 0x138)) {
                AbsoluteCall record{session,
                                    __atomic_load_n(&begin_count, __ATOMIC_RELAXED),
                                    __atomic_load_n(&collision_count, __ATOMIC_RELAXED),
                                    __atomic_load_n(&frame, __ATOMIC_RELAXED),
                                    at<unsigned long>(e, 0x68),
                                    at<unsigned>(owner, 8),
                                    target,
                                    kind,
                                    at<int>(e, 0x130),
                                    arg4,
                                    arg5,
                                    at<float>(e, 0x30),
                                    at<int>(e, 0x38),
                                    at<int>(e, 0x3c),
                                    at<int>(e, 0x40),
                                    at<int>(e, 0x44),
                                    *point};
                // Absolute calls are rare. Serialize whole-record appends in this optional probe.
                static bool lock;
                while (__atomic_test_and_set(&lock, __ATOMIC_ACQUIRE)) {
                }
                const JournalPart part{&record, sizeof(record)};
                absolute_journal.append(&part, 1, sizeof(record));
                __atomic_clear(&lock, __ATOMIC_RELEASE);
            }
        }
    }
    return original_absolute(module, kind, target, point, arg4, arg5);
}
