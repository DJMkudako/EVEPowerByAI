from transitions import Machine

class EVEAgentState:
    states = ['idle', 'mining', 'warping', 'docking', 'combat', 'loading', 'evacuating']
    
    def __init__(self):
        self.machine = Machine(
            model=self,
            states=EVEAgentState.states,
            initial='idle',
            auto_transitions=False
        )
        self._setup_transitions()
        self.last_warp_time = None
        self.last_action = None

    def _setup_transitions(self):
        # 基础流转
        self.machine.add_transition('start_warp', 'idle', 'warping', before='record_warp')
        self.machine.add_transition('warp_complete', 'warping', 'idle', after='reset_warp')
        self.machine.add_transition('start_dock', 'idle', 'docking')
        self.machine.add_transition('dock_complete', 'docking', 'idle')
        self.machine.add_transition('enter_combat', 'idle', 'combat')
        self.machine.add_transition('exit_combat', 'combat', 'idle')
        self.machine.add_transition('start_loading', '*', 'loading')
        self.machine.add_transition('loading_done', 'loading', 'idle')
        self.machine.add_transition('trigger_evacuate', '*', 'evacuating')

    def record_warp(self):
        self.last_warp_time = self._now()

    def reset_warp(self):
        self.last_warp_time = None
        self.last_action = 'warp'

    def _now(self):
        import time
        return time.time()

    def is_warp_timeout(self, timeout_sec=8):
        if not self.last_warp_time:
            return False
        return self._now() - self.last_warp_time > timeout_sec