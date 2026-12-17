<?php

namespace App\Events;

use Illuminate\Broadcasting\PrivateChannel;
use Illuminate\Contracts\Broadcasting\ShouldBroadcastNow;

final class OrderSent implements ShouldBroadcastNow
{
    public function __construct(public readonly int $pedido_id) {}

    public function broadcastOn(): PrivateChannel
    {
        return new PrivateChannel('cocina');
    }

    public function broadcastAs(): string
    {
        return 'pedido.enviado';
    }
}
