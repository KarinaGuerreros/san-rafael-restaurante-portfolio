<?php

namespace App\Events;

use Illuminate\Broadcasting\PrivateChannel;
use Illuminate\Contracts\Broadcasting\ShouldBroadcastNow;

final class OrderResolved implements ShouldBroadcastNow
{
    public function __construct(private int $order, private int $waiter) {}

    public function broadcastOn(): array
    {
        return [new PrivateChannel('cocina'), new PrivateChannel("atencion.$this->waiter")];
    }

    public function broadcastAs(): string
    {
        return 'pedido.resuelto';
    }

    public function broadcastWith(): array
    {
        return ['pedido_id' => $this->order];
    }
}
